"""Extra quick choices must come from the current CLI report."""
from functools import lru_cache
from pathlib import Path
import os
import re
import subprocess

BREW=Path('Library/Caches/Homebrew/downloads')
GEOD=Path('Library/Containers/com.apple.geod/Data/tmp')
PREVIEWS=Path('Library/Messages/Caches/Previews/Attachments')
HELP_INDEX=Path('Library/Caches/com.apple.helpd/Generated')
UUID=re.compile(r'[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}',re.I)
BOTTLE=re.compile(r'[0-9a-f]{64}--[a-zA-Z0-9@+_.-]+\.(?:bottle_manifest\.json|bottle\.tar\.gz)')


@lru_cache(maxsize=1)
def darwin_cache_root():
    """Only the current user's Darwin cache. Never infer this from a report line."""
    try:
        raw=subprocess.check_output(['/usr/bin/getconf','DARWIN_USER_CACHE_DIR'],
                                    timeout=3,stderr=subprocess.DEVNULL,text=True).strip()
        base=Path(raw)
        if not re.fullmatch(r'/(?:private/)?var/folders/[\w-]+/[\w-]+/C',str(base)):
            return None
        canonical=Path('/private/var')/base.relative_to('/var') if base.parts[1]=='var' else base
        if base.resolve(strict=True)==canonical and canonical.stat().st_uid==os.getuid():
            return canonical
    except (OSError,ValueError,subprocess.SubprocessError):
        pass
    return None


def clang_root():
    root = darwin_cache_root()
    return root / 'clang/ModuleCache' if root else None


def clang(p):
    return p.parts[:3]==('/','private','var') and p.name=='ModuleCache' and p==clang_root()


def canonical(p):
    if p.parts[:2]==('/','var') and p.name=='ModuleCache':
        actual=Path('/private')/p.relative_to('/')
        if clang(actual):
            return actual
    return p


def paths(p):
    yield p
    if clang(p):
        yield Path('/')/p.relative_to('/private')


def kind(p):
    if clang(p):
        return 'clang'
    try:
        rel=p.relative_to(Path.home())
    except ValueError:
        return ''
    if rel.parent==BREW and BOTTLE.fullmatch(p.name):
        return 'brew'
    if rel.parent==GEOD and UUID.fullmatch(p.name):
        return 'geod'
    if rel.parent==PREVIEWS and re.fullmatch(r'[0-9a-f]{2}',p.name):
        return 'preview'
    if rel==HELP_INDEX:
        return 'help'
    return ''
