"""Read-only discovery. An unrecognised bundle ID is never proof of removal."""
from pathlib import Path
import os
import plistlib
import re
import subprocess
import time

import care
import targets

SYSTEM='System data'
MANAGED='Managed by macOS'
APPS='Manage separately'
TRASH='Trash'
OBSERVE=(SYSTEM,MANAGED,APPS,TRASH)
VENDORS={'OrbStack':('OrbStack.app','Library/Group Containers/HUAQ24HBR6.dev.orbstack'),
         'LM Studio models':('LM Studio.app','.lmstudio/models')}
BUNDLE=re.compile(r'[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){2,}')
ROOTS=('Containers','Application Scripts','HTTPStorages','WebKit','Preferences',
       'Application Support','Group Containers','Caches','Logs')
SKIP=('com.apple.','group.com.apple.','com.microsoft.office.','com.apple-','system.')


def observed(group,home):
    if group==TRASH:
        yield home/'.Trash','Local Trash'
    elif group==APPS:
        for title,(_,rel) in VENDORS.items():
            yield home/rel,title
    elif group==SYSTEM:
        yield Path('/private/var/log'),'System logs · /private/var/log'
        yield Path('/private/var/db/diagnostics/Persist'),'Unified logs · Persist'
    elif group==MANAGED:
        yield Path('/System/Volumes/Data/.Spotlight-V100'),'Spotlight'
        yield Path('/private/var/db/uuidtext'),'Log support files'
        yield home/'Library/Caches/CloudKit','CloudKit'


def applications(home,partial,group):
    roots=[Path('/Applications'),home/'Applications',Path('/System/Applications')]
    try:
        listing=subprocess.run(['/usr/bin/mdfind','-0','kMDItemContentType == "com.apple.application-bundle"'],
                check=True,capture_output=True,timeout=8).stdout.decode().split('\0')
    except (OSError,ValueError,subprocess.SubprocessError):
        listing=[]
        partial.add(group)
    apps={Path(s) for s in listing if s.startswith(('/Applications/','/System/Applications/',str(home)+'/')) and s.endswith('.app') and '.Trash' not in Path(s).parts}
    for root in roots:
        try:
            if root.is_dir():
                apps.update(root.glob('*.app'))
                apps.update((root/'Utilities').glob('*.app'))
        except OSError:
            partial.add(group)
    ids=set()
    for app in apps:
        for candidate in [app,*app.glob('Contents/PlugIns/*.appex'),*app.glob('Contents/Library/LoginItems/*.app')]:
            try:
                meta=plistlib.loads((candidate/'Contents/Info.plist').read_bytes())
                bid=meta.get('CFBundleIdentifier')
                if isinstance(bid,str) and bid:
                    ids.add(bid.casefold())
            except (OSError,ValueError,AttributeError,plistlib.InvalidFileException):
                continue
    return ids


def leftovers(home,history,children,partial,group):
    installed=applications(home,partial,group)
    if not installed:
        partial.add(group)
    known={bid.casefold() for bid in history}
    matches={}

    def absent(bid):
        return (BUNDLE.fullmatch(bid) and not bid.startswith(SKIP) and
                not any(bid == i or bid.startswith(i+'.') or i.startswith(bid+'.') for i in installed))

    for root in ROOTS:
        for path in children(home/'Library'/root):
            bid=path.name
            if root=='Preferences':
                if not bid.endswith('.plist'):
                    continue
                bid=bid[:-6]
            if root=='HTTPStorages':
                bid=bid.removesuffix('.binarycookies')
            if root=='Group Containers':
                bid=re.sub(r'^(?:[A-Z0-9]{10}|group)\.','',bid)
            bid=bid.casefold()
            if not absent(bid):
                continue
            matches.setdefault(bid,[]).append((path,root))
    # Keep the original evidence threshold. A Darwin cache on its own
    # does not establish that an app was removed.
    cache = targets.darwin_cache_root()
    if cache is None:
        partial.add(group)
    else:
        for path in children(cache):
            bid = path.name.casefold()
            if bid in matches or (bid in known and absent(bid)):
                matches.setdefault(bid, []).append((path, 'Darwin cache'))
    for bid,entries in sorted(matches.items()):
        families={r for _,r in entries if r != 'Darwin cache'}
        if bid not in known and (not installed or ('Containers' not in families and len(families)<2)):
            continue
        for path,root in entries:
            label='Shared data' if root=='Group Containers' else 'Check app ownership'
            yield path,f'{bid} · {root} · {label}',False


def older_kegs(prefix):
    """Report older versions only if the opt symlink identifies a newer active keg."""
    cellar=prefix/'Cellar'
    if not cellar.is_dir() or cellar.resolve()!=cellar:
        return
    def version(name):
        return tuple(map(int,re.findall(r'\d+',name))) if re.fullmatch(r'\d+(?:[._-]\d+)*',name) else ()
    for formula in cellar.iterdir():
        active=prefix/'opt'/formula.name
        if formula.is_symlink() or not active.is_symlink():
            continue
        current=active.resolve()
        if current.parent!=formula or not current.is_dir():
            continue
        for keg in formula.iterdir():
            if (keg.is_dir() and not keg.is_symlink() and (keg/'INSTALL_RECEIPT.json').is_file()
                    and ()<version(keg.name)<version(current.name)):
                yield keg,f'Homebrew · {formula.name} {keg.name} · Review with brew cleanup -n',False


def nested_projects(partial):
    """Bounded fallback for stale packages omitted from CLI output. Review only."""
    pending=[(root,0) for root in care.roots()]
    visited=set()
    deadline=time.monotonic()+6
    while pending:
        if len(visited)>=12000 or time.monotonic()>deadline:
            partial.add(care.PURGE)
            break
        root,depth=pending.pop()
        if root in visited:
            continue
        visited.add(root)
        try:
            with os.scandir(root) as entries:
                for e in entries:
                    if e.name.startswith('.') or not e.is_dir(follow_symlinks=False):
                        continue
                    path=Path(e.path)
                    if e.name=='node_modules':
                        if e.stat().st_mtime < time.time()-30*86400 and care.project(path):
                            yield path,root.name+' · node_modules · Not approved by Mole'
                    elif depth<5 and e.name not in ('venv','build','dist','target','vendor','Pods','out','__pycache__') and not e.name.endswith('.app') and not path.is_mount():
                        pending.append((path,depth+1))
        except OSError:
            partial.add(care.PURGE)
