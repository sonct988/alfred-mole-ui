"""Extra local measurements. No file removal, app launches or privilege requests."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import fnmatch
import os
import re
import stat
import subprocess
import time
import unicodedata

import reports, care, json, plistlib, zipfile, inventory, recommended, targets
from selection import identity

BROWSER='Browser caches'
AI='AI tools'
DEV='Developer tools'
LEFT='Possible app leftovers'
INSTALL='Installers'
UPDATES='Update packages'
CONTAINERS='App containers'
LOCAL='App caches and logs'
GROUPS=(BROWSER,CONTAINERS,LOCAL,UPDATES,care.AERIAL,AI,DEV,care.PURGE,LEFT,INSTALL)+inventory.OBSERVE
CHROMIUM=care.BROWSERS
AI_APPS=('Claude','Claude-3p','Codex','Cursor','LM Studio','ChatGPT','Windsurf')
DEV_CACHES=('Library/Caches/Homebrew/downloads','Library/Caches/pip/http-v2',
            'Library/Caches/pip/wheels','Library/Caches/go-build','Library/Caches/deno/gen',
            'Library/Caches/org.swift.swiftpm/repositories','.cache/pip/http-v2','.cache/go-build')
CODE_CACHE=('Cache','Code Cache','GPUCache','DawnWebGPUCache','DawnGraphiteCache','GraphiteDawnCache')
WEB_CACHE=CODE_CACHE+('Service Worker/CacheStorage','Service Worker/ScriptCache')


def key(path):
    return unicodedata.normalize('NFC',str(path)).casefold().rstrip('/')


def rules(raw):
    home=str(Path.home())
    for line in raw.splitlines():
        line=line.strip()
        if not line or line.startswith('#'):
            continue
        line=line.replace('${HOME}',home).replace('$HOME',home)
        if line=='~' or line.startswith('~/'):
            line=home+line[1:]
        if line.startswith('/'):
            yield key(os.path.normpath(line))


def excluded(path,patterns):
    """Protect matching ancestors as well as targets that contain protected children."""
    names=[key(path)]+[key(p) for p in path.parents]
    for pat in patterns:
        if any(fnmatch.fnmatchcase(n,pat) for n in names):
            return True
        pieces=pat.split('/')
        if len(pieces)>len(path.parts) and fnmatch.fnmatchcase(names[0],'/'.join(pieces[:len(path.parts)])):
            return True
    return False


def plain(path):
    try:
        return path.resolve(strict=True)==path and not path.is_mount() and str(path).isprintable()
    except (OSError,RuntimeError):
        return False


def removed_ids(home):
    """Use only recent Mole uninstall records, never infer removal from an unknown folder."""
    history=home/'Library/Logs/mole/operations.log'
    if not history.is_file() or not plain(history):
        return set()
    with history.open('rb') as f:
        f.seek(max(0,os.fstat(f.fileno()).st_size-2_000_000))
        lines=f.read().decode(errors='replace').splitlines()
    ids=set()
    for line in lines:
        if 'uninstall' not in line or 'TRASHED' not in line:
            continue
        match=re.search(r'/(?:Containers|Caches|Application Scripts|Preferences|WebKit|HTTPStorages|Application Support|C|T)/(?:com\.apple\.WebKit\.\w+\+)?([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2,})(?=\s|$)',line)
        if match:
            bid=match[1].removesuffix('.plist').removesuffix('.binarycookies')
            if not bid.startswith('com.apple.'):
                ids.add(bid)
    for folder in (Path('/Applications'),home/'Applications'):
        for app in folder.glob('*.app') if ids else ():
            try:
                ids.discard(plistlib.loads((app/'Contents/Info.plist').read_bytes()).get('CFBundleIdentifier'))
            except (ValueError,plistlib.InvalidFileException,OSError):
                continue
    return ids


def discover(group,home,partial):
    library=home/'Library'
    caches=library/'Caches'
    support=library/'Application Support'

    def children(root):
        try:
            if not root.exists() or not plain(root) or not root.is_dir():
                return []
            return sorted(root.iterdir())
        except OSError:
            partial.add(group)
            return []

    if group in inventory.OBSERVE:
        for p,title in inventory.observed(group,home):
            yield p,title,False
    elif group==BROWSER:
        for vendor in CHROMIUM:
            for base in (caches,support):
                for profile in children(base/vendor):
                    if not re.fullmatch(r'Default|Profile [0-9]+|Guest Profile',profile.name):
                        continue
                    for leaf in WEB_CACHE:
                        label=vendor.split('/')[0]+' · '+profile.name+' · '+leaf.split('/')[-1]
                        yield profile/leaf,label,base==caches and leaf in CODE_CACHE
        for profile in children(caches/'Firefox/Profiles'):
            yield profile/'cache2','Firefox · '+profile.name,True
        for leaf in ('com.apple.Safari/WebKitCache','com.apple.Safari/Cache.db'):
            yield caches/leaf,'Safari · '+Path(leaf).name,False
    elif group==care.AERIAL:
        names={}
        try:
            manifest=(home/care.WALL/'aerials/manifest/entries.json')
            if plain(manifest) and manifest.stat().st_size<16_000_000:
                for item in json.loads(manifest.read_bytes())['assets']:
                    names[item['id'].lower()]=item['accessibilityLabel']
        except (ValueError,KeyError,TypeError,AttributeError,OSError):
            pass
        for p in children(home/care.VIDEOS):
            if care.MOV.fullmatch(p.name):
                yield p,names.get(p.stem.lower()) or 'Aerial · '+p.stem[:8],False
    elif group==CONTAINERS:
        for bid in care.CONTAINERS:
            root=library/'Containers'/bid/'Data/Library'
            if bid in ('com.apple.mediaanalysisd','com.apple.photoanalysisd'):
                yield root/'Caches'/bid,bid+' · Media cache',False
            else:
                for leaf in ('Caches','Logs'):
                    yield root/leaf,bid+' · '+leaf,False
        for container in children(library/'Containers'):
            if container.name not in care.CONTAINERS and inventory.BUNDLE.fullmatch(container.name):
                yield container/'Data/Library/Caches',container.name+' · Cache',False
    elif group==UPDATES:
        for app in ('zalo','notion'):
            for p in children(support/'Caches'/(app+'-updater')/'pending'):
                if p.suffix.lower()=='.zip':
                    yield p,app.capitalize()+' · Pending update',False
    elif group==LOCAL:
        yield home/'.cache/fontconfig','Fontconfig · Font cache',False
        for bid in ('com.apple.nsurlsessiond','com.apple.icloudmailagent','com.apple.businessservicesd',
                    'com.apple.VisualIntelligenceCore','com.apple.appstorecomponentsd','com.apple.tipsd',
                    'com.apple.parsecd','com.apple.helpd','com.apple.osanalytics','com.apple.amsengagementd'):
            yield caches/bid,bid,False
        for leaf in ('com.apple.iWork.DocumentResources','com.apple.iWork.Fonts'):
            yield library/'Group Containers/group.com.apple.iWork/Library/Caches'/leaf,leaf,False
        for app in ('obsidian','ZaloData','GitHub Desktop','Dropbox'):
            for leaf in care.LEAVES:
                yield support/app/leaf,app+' · '+leaf,False
        for bid in ('com.colliderli.iina','com.goodmeet.desktop.helper','com.dropbox.DropboxUpdater'):
            yield caches/bid,bid,False
    elif group==AI:
        yield home/'.codex/.tmp/plugins','Codex · Temporary plugins',False
        yield support/'Claude/Shared Dictionary/cache','Claude · Shared dictionary',False
        for leaf in ('Shared Dictionary/cache','Code Cache'):
            yield support/'Claude/Partitions/cowork-file-preview'/leaf,'Claude · File preview · '+leaf,False
        versions={}
        for p in children(home/'.lmstudio/extensions/backends'):
            match=re.fullmatch(r'(.+)-(\d+\.\d+\.\d+)',p.name)
            if match:
                versions.setdefault(match[1],[]).append((tuple(map(int,match[2].split('.'))),p))
        for entries in versions.values():
            for _,p in sorted(entries)[:-1]:
                yield p,'LM Studio · Older backend · '+p.name,False
        for app in AI_APPS:
            for base in (support,caches):
                for leaf in CODE_CACHE:
                    yield base/app/leaf,app+' · '+leaf,base==caches
        for bid in ('com.openai.codex','com.openai.chat','com.anthropic.claudefordesktop','com.todesktop.230313mzl4w4u92'):
            for leaf in ('fsCachedData','WebKitCache'):
                yield caches/bid/leaf,bid+' · '+leaf,True
    elif group==DEV:
        for prefix in (Path('/opt/homebrew'),Path('/usr/local')):
            yield from inventory.older_kegs(prefix)
        for name in ('.cache/node/corepack','.npm/_npx','Library/pnpm/store'):
            yield home/name,name,False
        for name in DEV_CACHES:
            yield home/name,' · '.join(Path(name).parts[-2:]),True
        for name,label in (('Library/Developer/Xcode/DerivedData','Xcode · Derived Data'),
                           ('.npm/_cacache','npm · Package cache'),('.npm/_logs','npm · Logs'),
                           ('.cache/uv','uv · Package cache'),('Library/Caches/Yarn','Yarn · Cache'),
                           ('Library/Caches/pnpm/metadata','pnpm · Metadata')):
            yield home/name,label,False
        yield caches/'deno','Deno · Cache',False
    elif group==LEFT:
        yield from inventory.leftovers(home,removed_ids(home),children,partial,group)
    elif group==INSTALL:
        cutoff=time.time()-14*86400
        for top in ('Downloads','Desktop'):
            for p in children(home/top):
                if p.name.startswith('.') or p.suffix.lower() not in ('.dmg','.pkg','.mpkg','.zip'):
                    continue
                try:
                    st=p.lstat()
                    if stat.S_ISREG(st.st_mode) and max(st.st_mtime,getattr(st,'st_birthtime',0))<=cutoff:
                        if p.suffix.lower()=='.zip':
                            if st.st_size>512*1024**2:
                                continue
                            with zipfile.ZipFile(p) as archive:
                                if not any(i.filename.lower().endswith(('.app/contents/info.plist','.pkg','.dmg')) for i in archive.infolist()):
                                    continue
                        yield p,p.name,False
                except zipfile.BadZipFile:
                    continue
                except OSError:
                    partial.add(group)


def measure(item):
    path,title,selectable=item
    try:
        st=path.lstat()
        if stat.S_ISREG(st.st_mode):
            return st.st_blocks*512
        proc=subprocess.run(['/usr/bin/du','-skx',str(path)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                            timeout=12,stdin=subprocess.DEVNULL,check=True)
        return int(proc.stdout.split()[0])*1024
    except (OSError,subprocess.SubprocessError,ValueError,IndexError):
        return None


def extend(data,raw_rules,progress=lambda *args:None):
    """Merge with the CLI at path boundaries. Never add a second copy of a subtree."""
    start=time.monotonic()
    patterns=list(rules(raw_rules))
    home=Path.home()
    rows=data['rows']
    seen=set()
    ancestors=set()
    partial=set()

    def remember(p):
        seen.add(key(p))
        ancestors.update(key(q) for q in p.parents)

    for row in rows:
        if row['detail']:
            p=Path(row['path'])
            remember(p)
            if any(excluded(q,patterns) for q in targets.paths(p)):
                row.update(identity=None,hint='Protected',picked=False)

    # Trash is a separate read-only total. Mole can itemise its contents in
    # User essentials. Never offer those children as independent selections.
    trash=home/'.Trash'
    for row in rows:
        if trash in Path(row['path']).parents or Path(row['path'])==trash:
            row.update(identity=None,picked=False)
    extra=[]
    approved=set()
    def candidates(group):
        if group==care.PURGE:
            approved.update(care.purge(raw_rules))
            for p in sorted(approved,key=lambda x:len(x.parts)):
                yield p,p.parent.name+' · '+p.name,False
            for p,label in inventory.nested_projects(partial):
                if p not in approved:
                    yield p,label,False
        else:
            yield from discover(group,home,partial)

    def unavailable(group,p,label):
        partial.add(group)
        if group in inventory.OBSERVE or group == LEFT:
            extra.append(dict(group=group,path=str(p),title=label,bytes=0,identity=None,
                              detail='Size unavailable',hint='Access limited',picked=False,extra=True))
    with ThreadPoolExecutor(max_workers=3) as pool:
        # Reserve orphan containers before enumerating nested cache directories.
        order=(LEFT,)+tuple(g for g in GROUPS if g!=LEFT)
        for number,group in enumerate(order,1):
            progress(group,number,len(GROUPS))
            planned=[]
            try:
                for p,label,eligible in candidates(group):
                    if group!=inventory.TRASH and (key(p) in seen or key(p) in ancestors or any(key(a) in seen for a in p.parents)):
                        continue
                    if group!=inventory.TRASH and excluded(p,patterns):
                        continue
                    try:
                        mode=p.lstat().st_mode
                    except (FileNotFoundError,NotADirectoryError):
                        continue
                    except OSError:
                        unavailable(group,p,label)
                        continue
                    if not plain(p) or not (stat.S_ISDIR(mode) or (not eligible and stat.S_ISREG(mode))):
                        continue
                    remember(p)
                    planned.append((p,label,eligible))
            except (ValueError,OSError,subprocess.SubprocessError):
                partial.add(group)
            for offset in range(0,len(planned),9):
                if time.monotonic()-start>240:
                    partial.add(group)
                    break
                chunk=planned[offset:offset+9]
                for (path,label,can_check),size in zip(chunk,pool.map(measure,chunk)):
                    if size is None:
                        unavailable(group,path,label)
                        continue
                    if not size and group!=inventory.TRASH:
                        continue
                    ident=identity(str(path),'clean') if can_check else None
                    extra.append(dict(group=group,path=str(path),title=label,bytes=size,identity=ident,
                                      detail=reports.size(size),hint='' if ident else 'Review only',
                                      picked=False,extra=True))
    extra.sort(key=lambda row:-row['bytes'])
    rows.extend(extra)
    groups=list(dict.fromkeys(r['group'] for r in rows))
    # Empty and partially readable groups remain visible.
    data['groups']=[g for g in groups if g not in GROUPS and g!='Skipped and protected']+list(GROUPS)
    if 'Skipped and protected' in groups:
        data['groups'].append('Skipped and protected')
    if any(r['group']==inventory.TRASH for r in extra):
        rows[:]=[r for r in rows if r['group']==inventory.TRASH or not (
                 Path(r['path'])==trash or trash in Path(r['path']).parents)]
    data['additional']=sum(r['bytes'] for r in extra if r['group'] not in inventory.OBSERVE)
    data['selectionPolicy']=4
    progress('Checking active apps and protected paths',len(GROUPS),len(GROUPS))
    choices=[]
    for row in rows:
        if not row['detail'] or row['hint'] in ('Protected','Included in parent'):
            continue
        if row['group'] in inventory.OBSERVE or row['group'] in (LEFT,INSTALL):
            row.update(identity=None,hint='Access limited' if row['detail']=='Size unavailable' else 'Review only')
            continue
        if row['group']==care.PURGE and (Path(row['path']) not in approved or not care.project(Path(row['path']))):
            row.update(identity=None,hint='Review only')
            continue
        p=Path(row['path'])
        try:
            if (home not in p.parents and not targets.clang(p)) or not plain(p):
                row['identity']=None
                continue
            if not recommended.safe_path(p):
                row.update(identity=None,hint='Protected')
                continue
            if not targets.clang(p) and care.special(p) and row['bytes']:
                row.update(identity=identity(str(p),'clean'),manual=True)
            if row['identity']:
                stamp=None
                if not row.get('extra') and row['bytes'] and row['group']!=care.PURGE:
                    stamp=recommended.snapshot(p)
                if targets.kind(p) and not stamp:
                    row.update(identity=None,hint='Review only')
                    continue
                row['manual']=not stamp
                if stamp:
                    row['quickStamp']=stamp
                choices.append(row)
        except (OSError,ValueError):
            row.update(identity=None,hint='Unavailable')
    try:
        reasons=care.check(choices)
    except (OSError,ValueError,subprocess.SubprocessError):
        reasons=['Path check error']*len(choices)
    if len(reasons)!=len(choices):
        reasons=['Path check error']*len(choices)
    data['checkErrors']=sorted(set(reasons).intersection(care.UNVERIFIED))
    for row,reason in zip(choices,reasons):
        if reason.startswith('Quit ') and row['bytes']:
            row['hint']=reason
        elif reason:
            row.update(identity=None,hint=reason)
            if reason in care.UNVERIFIED:
                partial.add(row['group'])
        else:
            row['hint']='Individual' if row.get('manual') else 'Recommended'
    data['guarded']=True
    data['incomplete']=sorted(partial)
    data['time']=time.time()
    return data
