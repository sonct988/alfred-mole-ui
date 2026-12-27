"""Narrow opt-in targets and live checks shared by scan, review and confirmation."""
from pathlib import Path
import os
import plistlib
import re
import stat
import subprocess
import tempfile
import time

import menu, targets, quit_apps
import stream

SUPPORT=Path('Library/Application Support')
WALL=SUPPORT/'com.apple.wallpaper'
VIDEOS=WALL/'aerials/videos'
MOV=re.compile(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\.mov',re.I)
BROWSERS=('Google/Chrome','Google/Chrome Beta','BraveSoftware/Brave-Browser',
          'Microsoft Edge','Microsoft Edge Beta','Microsoft Edge Canary','Microsoft Edge Dev',
          'Chromium','Vivaldi','Arc/User Data','CocCoc/Browser')
APPS=('Claude','Claude-3p','Codex','Cursor','LM Studio','ChatGPT','Windsurf','obsidian','ZaloData')
LEAVES=('DawnWebGPUCache','DawnGraphiteCache','GraphiteDawnCache','Cache','Code Cache','GPUCache','Service Worker/CacheStorage','Shared Dictionary/cache')
CONTAINERS=('app.filmnoir.appstore','app.reeder','com.microsoft.Excel','com.microsoft.Word',
            'com.apple.iBooksX','com.iphoneadd.copybox','com.goodnotesapp.x','com.apple.AppStore',
            'com.apple.Numbers','com.apple.Keynote','com.apple.TestFlight','com.apple.weather',
            'com.apple.mediaanalysisd','com.apple.photoanalysisd','com.lukilabs.lukiapp',
            'com.apple.Preview','com.microsoft.Powerpoint','com.apple.podcasts','com.apple.findmy')
ROOTS=('Documents/GitHub','GitHub','Developer','Code','dev','Projects','Workspace','www','Repos','Development')
PURGE='Purge · Project artifacts'
AERIAL='Aerial videos'


def config():
    path=Path.home()/'.config/mole/purge_paths'
    if not os.path.lexists(path):
        return None
    if path.is_symlink() or not path.is_file() or path.stat().st_uid!=os.getuid():
        return ''
    return path.read_text(errors='replace')


def roots():
    home=Path.home()
    raw=config()
    names=raw.splitlines() if raw is not None else [str(home/k) for k in ROOTS]
    for name in names:
        name=name.strip().replace('$HOME/',str(home)+'/')
        if not name.startswith(('/','~/')) or not name.isprintable():
            continue
        p=Path(name).expanduser()
        if home in p.parents and p.relative_to(home).parts[0] not in ('Library','.Trash','.config') and p.is_dir() and p.resolve()==p and not p.is_mount():
            yield p


def purge(whitelist):
    """Mole may save auto-detected roots even in preview. Isolate that state."""
    bases=list(roots())
    if not bases:
        if config() is not None:
            raise ValueError
        return set()
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp).resolve()
        folder=home/'.config/mole'
        folder.mkdir(parents=True)
        (folder/'purge_paths').write_text(''.join(str(p)+'\n' for p in bases))
        (folder/'whitelist').write_text(whitelist.replace('~/',str(Path.home())+'/').replace('$HOME/',str(Path.home())+'/'))
        run=subprocess.run(['mo','purge','--dry-run'],env=dict(PATH=menu.PATH_STRING,HOME=str(home),
                           NO_COLOR='1',MOLE_DRY_RUN='1'),start_new_session=True,stdin=subprocess.DEVNULL,
                           capture_output=True,timeout=150,check=True)
    log=stream.ANSI.sub('',run.stdout.decode(errors='replace'))
    if not re.search(r'Dry run complete|[Nn]o .*?(?:artifacts|projects|clean|purge|found)',log):
        raise ValueError
    result=set()
    for line in log.splitlines():
        match=re.fullmatch(r'\s*(?:✓\s*)?\[DRY RUN\] (/.*),\s*[\d.]+\s*[KMGT]?B\s*',line)
        if not match:
            continue
        p=Path(match[1])
        if any(base in p.parents for base in bases) and p.is_dir() and p.resolve()==p and p.name in (
                'node_modules','.build','build','dist','target','__pycache__','.pytest_cache','.next','.turbo','.venv','venv','.gradle','DerivedData','.cache','out','vendor'):
            result.add(p)
    if '[DRY RUN]' in log and not result:
        raise ValueError
    return result


def project(p):
    parent=p.parent
    if not any(root in parent.parents or root==parent for root in roots()):
        return False
    if p.name=='node_modules':
        return (parent/'package.json').is_file() and any((parent/n).is_file() for n in
                    ('yarn.lock','pnpm-lock.yaml','package-lock.json','bun.lock','bun.lockb'))
    return p.name=='.build' and (parent/'Package.swift').is_file()


def special(p):
    """Only exact leaves. Never permit an application profile or a container root."""
    home=Path.home()
    r=p.relative_to(home)
    if not p.is_dir():
        if not p.is_file() or p.stat().st_nlink!=1:
            return False
        if r.parent==VIDEOS:
            return bool(MOV.fullmatch(r.name))
        if r.parent in (SUPPORT/'Caches/zalo-updater/pending',SUPPORT/'Caches/notion-updater/pending'):
            return p.suffix.lower()=='.zip' and p.stat().st_mtime<time.time()-86400
        if r.parent==Path('.npm/_logs'):
            return p.suffix=='.log'
        return False
    if r in (Path('.cache/fontconfig'),Path('Library/Caches/com.goodmeet.desktop.helper'),Path('Library/Caches/com.colliderli.iina'),Path('.npm/_logs'),Path('.codex/.tmp/plugins'),SUPPORT/'ZaloData/Cache/Cache_Data'):
        return True
    if r.parts[:2]==('Library','Containers') and len(r.parts)>=6 and r.parts[2] in CONTAINERS:
        leaf=r.parts[3:]
        if r.parts[2] in ('com.apple.mediaanalysisd','com.apple.photoanalysisd'):
            return leaf==('Data','Library','Caches',r.parts[2])
        return leaf in (('Data','Library','Caches'),('Data','Library','Logs'))
    if SUPPORT in r.parents:
        parts=r.relative_to(SUPPORT).parts
        if parts[0] in APPS and '/'.join(parts[1:]) in LEAVES:
            return True
        if parts[:3]==('Claude','Partitions','cowork-file-preview') and '/'.join(parts[3:]) in LEAVES:
            return True
        for app in BROWSERS:
            base=SUPPORT/app
            if base in r.parents:
                rel=r.relative_to(base).parts
                return bool(re.fullmatch(r'Default|Profile [0-9]+|Guest Profile',rel[0]) and '/'.join(rel[1:]) in LEAVES)
    return p.name in ('node_modules','.build') and project(p)


def protections(paths):
    """Consult the installed Mole policy in one process. Arguments are literal paths."""
    policy=next((p for p in (Path(root)/'opt/mole/libexec/lib/core/app_protection.sh'
                             for root in ('/opt/homebrew','/usr/local')) if p.is_file()),None)
    if not policy:
        raise OSError
    script='''
source "$1"
shift
load_mole_whitelist "$HOME"
for p in "$@"; do
  if is_path_whitelisted "$p"; then echo W
  elif [[ $? != 1 ]]; then echo X
  elif should_protect_path "$p"; then echo P
  elif [[ $? == 1 ]]; then echo Y
  else echo X
  fi
done
'''
    run=subprocess.run(['/bin/bash','-c',script,'mole-policy',str(policy),*map(str,paths)],
                       env=dict(PATH=menu.PATH_STRING,HOME=str(Path.home())),capture_output=True,
                       timeout=45,check=True,stdin=subprocess.DEVNULL)
    flags=run.stdout.decode().splitlines()
    if len(flags)!=len(paths) or set(flags)-{'W','P','Y','X'} or run.stderr:
        raise ValueError
    return flags


PROBE_ERRORS=(OSError,ValueError,subprocess.SubprocessError)
UNVERIFIED=('Policy error','File check error','App check error','Path check error')


class ProbeError(ValueError):
    pass


def orb_warning(stderr):
    """Only the full known lsof diagnostic for the user's OrbStack NFS mount."""
    mount=re.escape(os.fsencode(Path.home()/'OrbStack'))
    return bool(re.fullmatch(rb"lsof: WARNING: can't stat\(\) nfs file system "+mount+
                            rb"\n[ \t]+Output information may be incomplete\.\n"
                            rb'[ \t]+assuming "dev=[\da-fA-F]+" from mount table\n?',stderr))


def intersects_mount(p):
    mount=Path.home()/'OrbStack'
    return any(q==mount or mount in q.parents or q in mount.parents
               for q in (p,p.resolve(strict=True)))


def probe(args,label):
    """A partial file listing is not proof that a path is idle."""
    for attempt in range(2):
        try:
            run=subprocess.run(args,capture_output=True,timeout=20,check=True,stdin=subprocess.DEVNULL)
            if not run.stdout.strip() or (run.stderr and not (
                    args[0]=='/usr/sbin/lsof' and label=='File check error' and orb_warning(run.stderr))):
                raise ValueError
            lines=run.stdout.decode(errors='replace').splitlines()
            if label=='File check error' and not any(x.startswith('n/') for x in lines):
                raise ValueError
            return lines
        except PROBE_ERRORS as error:
            if attempt:
                raise ProbeError(label) from error


def policy_flags(paths):
    # Limit argv length. Isolate a bad batch rather than locking unrelated items.
    flags=[]
    deadline=time.monotonic()+90
    for start in range(0,len(paths),48):
        batch=paths[start:start+48]
        for attempt in range(2):
            if time.monotonic()>=deadline:
                return flags+['X']*(len(paths)-len(flags))
            try:
                part=protections(batch)
                if len(part)!=len(batch):
                    raise ValueError
                flags.extend(part)
                break
            except PROBE_ERRORS:
                if attempt:
                    flags.extend(['X']*len(batch))
    return flags


def holds_socket(p):
    """Match Mole 1.77's shallow socket guard. Never follow directory links."""
    if not p.is_dir():
        return False
    def visit(folder,depth):
        with os.scandir(folder) as entries:
            for entry in entries:
                mode=entry.stat(follow_symlinks=False).st_mode
                if stat.S_ISSOCK(mode):
                    return True
                if depth>1 and stat.S_ISDIR(mode) and visit(entry.path,depth-1):
                    return True
        return False
    return visit(p,2)


class Activity:
    def __init__(self):
        self.opened=set()
        for line in probe(['/usr/sbin/lsof','-nP','-u',str(os.getuid()),'-Fn'],'File check error'):
            if line.startswith('n/'):
                p=Path(line[1:])
                if p.parts[:2]==('/','var'):
                    p=Path('/private')/p.relative_to('/')
                if Path.home() in p.parents or p.parts[:3]==('/','private','var'):
                    self.opened.add(p)
                    self.opened.update(p.parents)
        running=probe(['/bin/ps','-axo','comm='],'App check error')
        self.executables={Path(s.strip()).name.casefold() for s in running}
        self.bundles=set()
        bundles={s.split('.app/')[0]+'.app' for s in running if '.app/' in s}
        for name in bundles:
            try:
                info=plistlib.loads((Path(name)/'Contents/Info.plist').read_bytes())
                if isinstance(info,dict) and isinstance(info.get('CFBundleIdentifier'),str):
                    self.bundles.add(info['CFBundleIdentifier'])
                    running.append(info['CFBundleIdentifier'])
            except (ValueError,OSError,plistlib.InvalidFileException):
                pass
        self.processes='\n'.join(running).casefold()

    def reason(self,p):
        if intersects_mount(p):
            return 'File check error'
        family=targets.kind(p)
        commands=getattr(self,'executables',set())
        if family=='clang':
            busy={'clang','clang++','clangd','swiftc','swift','swift-frontend','swift-driver','sourcekit-lsp',
                  'sourcekitservice','xcode','xcodebuild','xcbuild','xcbuildservice','swiftbuildservice'}
            if commands & busy or p in self.opened:
                return 'Build active'
            return 'Socket present' if holds_socket(p) else ''
        r=p.relative_to(Path.home())
        if family=='brew':
            if p in self.opened or commands & {'brew','brew.rb','brew.sh'}:
                return 'In use'
            # Ruby can be Homebrew's entry point. Match the tool, not its prefix.
            if hasattr(self,'brew_status'):
                return self.brew_status
            result=subprocess.run(['/usr/bin/pgrep','-f',r'/Library/Homebrew/brew[.]rb([ ]|$)|/bin/brew([ ]|$)'],
                                  capture_output=True,timeout=4)
            if result.returncode not in (0,1) or result.stderr:
                return 'App check error'
            self.brew_status='In use' if result.returncode==0 else ''
            return self.brew_status
        if holds_socket(p):
            return 'Socket present'
        bid=quit_apps.owner(p)
        if bid and bid in getattr(self,'bundles',set()):
            return 'Quit '+quit_apps.APPS[bid]
        if p in self.opened:
            return 'In use'
        if family=='preview':
            return 'In use' if commands & {'messages','imtransferservices'} else ''
        if family=='geod':
            return 'In use' if commands & {'geod','maps'} else ''
        if r.parent==VIDEOS:
            store=Path.home()/WALL/'Store/Index.plist'
            try:
                raw=store.read_bytes()
            except FileNotFoundError:
                raw=b''
            except OSError:
                return 'Check wallpaper'
            if p.stem.lower().encode() in raw.lower().replace(b'\0',b''):
                return 'Current wallpaper'
            return ''
        if p.name in ('node_modules','.build'):
            if p.parent in self.opened:
                return 'Project open'
            return ''
        parts=r.parts
        if parts[0] in ('.npm','.cache','.codex'):
            app=parts[1] if parts[0]=='.cache' else parts[0][1:]
        else:
            app=parts[2]
        if app=='Caches' and len(parts)>3:
            app=parts[3].removesuffix('-updater')
        names={'Google':('google chrome',),'CocCoc':('coccoc','cốc cốc','coc coc'),
               'BraveSoftware':('brave browser','brave-browser'),'ZaloData':('zalo',),
               'Microsoft Edge':('microsoft edge','msedge'),'npm':('npm','/node\n'),
               'Arc':('/arc.app/',),'com.openai.codex':('codex',)}
        for base in p.parents:
            if base==Path.home():
                break
            if os.path.lexists(base/'SingletonLock'):
                return 'In use'
        candidates=names.get(app,(app.casefold(),))
        if app=='com.colliderli.iina':
            candidates+=('/iina.app/',)
        if app=='com.goodmeet.desktop.helper':
            candidates+=('goodmeet',)
        if app.endswith(('.ShipIt','.helper','.Helper')):
            candidates+= (app.rsplit('.',1)[0].casefold(),)
        if app.startswith('com.apple.') and app.split('.')[-1].casefold() in commands:
            return 'In use'
        if any(n in self.processes for n in candidates):
            return 'In use'
        return ''


def check(rows):
    if not rows:
        return []
    paths=[Path(r['path']) for r in rows]
    flags=policy_flags(paths)
    for i,p in enumerate(paths):
        if targets.clang(p) and policy_flags(list(targets.paths(p))[1:])!=['Y']:
            flags[i]='P'
    try:
        active=Activity()
    except ProbeError as exc:
        return [str(exc)]*len(rows)
    except PROBE_ERRORS:
        return ['App check error']*len(rows)
    reasons=[]
    for p,flag in zip(paths,flags):
        if flag not in ('W','P','Y'):
            reasons.append('Policy error')
        elif flag=='W' or (flag=='P' and p.parent!=Path.home()/VIDEOS):
            reasons.append('Protected')
        else:
            try:
                reasons.append(active.reason(p))
            except (OSError,ValueError,IndexError,RuntimeError):
                reasons.append('Path check error')
    return reasons
