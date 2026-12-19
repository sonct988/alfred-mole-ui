"""Classify only CLI-reported paths. Snapshot eligible trees without following links."""
from pathlib import Path
import hashlib
import os
import re
import stat
import time
import targets

AGE=24*3600
LOGS=Path('Library/Logs')
DIAGNOSTICS=LOGS/'DiagnosticReports'
FONT=Path('.cache/fontconfig')
HELP=Path('Library/Caches/com.apple.helpd/fsCachedData')
CACHE_TREES={
    HELP, HELP.parent/'Generated', FONT,
    Path('Library/Application Support/ZaloData/Cache/Cache_Data'),
    Path('Library/Caches/com.apple.AppleMediaServices/DynamicUI'),
    Path('Library/Caches/com.crashlytics.data'),
    Path('Library/Caches/google-sdks-events'),
    Path('Library/Caches/io.sentry'),
}
MAX_ENTRIES=5000
MAX_BYTES=1_000_000_000


def snapshot(path):
    """Return a change detector only for a narrowly scoped, inspectable item."""
    try:
        family=targets.kind(path)
        rel=None if family=='clang' else path.relative_to(Path.home())
        if not safe_path(path) or path.resolve(strict=True)!=path or path.is_mount():
            return None
        st=path.lstat()
        directory=stat.S_ISDIR(st.st_mode)
        if family:
            if (family=='brew' and directory) or (family in ('clang','preview','help') and not directory):
                return None
        elif directory:
            if rel not in CACHE_TREES:
                return None
        elif rel.parent in (DIAGNOSTICS,LOGS):
            if rel.parent==DIAGNOSTICS:
                if path.suffix.casefold() not in ('.diag','.ips','.crash','.spin'):
                    return None
            elif not re.search(r'\.log(?:\.\d+)?(?:\.gz)?$',path.name,re.I):
                return None
            if max(st.st_mtime,st.st_ctime,getattr(st,'st_birthtime',0))>time.time()-AGE:
                return None
        elif rel.parent==FONT:
            if not re.fullmatch(r'[a-f0-9]{32}-[a-z0-9_]+\.cache-\d+',path.name):
                return None
        elif rel.parent==HELP:
            if not re.fullmatch(r'[0-9A-Fa-f-]{36}',path.name):
                return None
        else:
            return None

        digest=hashlib.sha256()
        todo=[path]
        entries=total=0
        while todo:
            item=todo.pop()
            info=item.lstat()
            entries+=1
            if (entries>MAX_ENTRIES or info.st_uid!=os.getuid() or info.st_dev!=st.st_dev
                    or getattr(info,'st_flags',0) or not str(item).isprintable() or not safe_path(item)):
                return None
            if stat.S_ISDIR(info.st_mode):
                if item!=path and (item.is_mount() or item.name.casefold().endswith(('.app','.bundle','.photoslibrary'))):
                    return None
                children=[]
                with os.scandir(item) as listing:
                    for child in listing:
                        children.append(Path(child.path))
                        if entries+len(todo)+len(children)>MAX_ENTRIES:
                            return None
                todo.extend(sorted(children))
            elif stat.S_ISREG(info.st_mode) and info.st_nlink==1:
                if family=='clang' and item.suffix not in ('.pcm','.swiftmodule','.timestamp'):
                    return None
                if family=='help' and item.suffix!='.cshelpindex':
                    return None
                total+=info.st_size
                if total>MAX_BYTES or info.st_size>100_000_000:
                    return None
            else:
                return None
            digest.update(repr((str(item),info.st_dev,info.st_ino,info.st_mode,info.st_size,
                                info.st_mtime_ns,info.st_ctime_ns)).encode())
        return digest.hexdigest() if total else None
    except (OSError,RuntimeError,ValueError):
        return None


def allowed(path):
    return bool(snapshot(path))


def unchanged(row):
    return (not row.get('extra') and bool(row.get('quickStamp'))
            and row['quickStamp']==snapshot(Path(row['path'])))


def safe_path(path):
    # Sensitive artifacts must never become candidates through a generic CLI cache row.
    if Path.home() in path.parents:
        rel=path.relative_to(Path.home())
        # macOS indexes the Keychain Access help book. Exempt only this exact
        # directory and locale index names, never a real keychain.
        if targets.HELP_INDEX in rel.parents:
            tail=rel.relative_to(targets.HELP_INDEX).parts
            if re.fullmatch(r'com[.]apple[.]keychainaccess[.]help[*][0-9.]+',tail[0]):
                return ((len(tail)==1 and path.is_dir()) or
                        (len(tail)==2 and bool(re.fullmatch(r'[A-Za-z0-9_-]+[.]cshelpindex',tail[1]))))
    elif targets.clang_root() and (path==targets.clang_root() or targets.clang_root() in path.parents):
        rel=path.relative_to(targets.clang_root())
    else:
        return False
    for part in rel.parts:
        name=part.casefold()
        if (any(word in name for word in ('hsts','cookies','login data','keychain','paymentsheets','token','credentials'))
                or name.endswith(('.pem','.cer','.crt','.p12','.key','.sqlite','.db'))
                or name in ('fpdi','local storage','indexeddb','session storage','sessions','passwords','cloudkit')
                or name.startswith('sap-setup')):
            return False
    return True
