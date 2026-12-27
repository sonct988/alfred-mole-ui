"""Read-only checks of exact bundle identifiers after a successful removal."""
from pathlib import Path
import re, subprocess
import reports


def audit(bundle_ids):
    library=Path.home()/'Library'
    roots=[]
    incomplete=False
    lines=[]
    for key in ('DARWIN_USER_CACHE_DIR','DARWIN_USER_TEMP_DIR'):
        try:
            path=Path(subprocess.check_output(['/usr/bin/getconf',key],timeout=3,text=True).strip())
            if not path.is_absolute() or path==Path('/'):
                raise ValueError
            roots.append(path)
        except (ValueError,OSError,subprocess.SubprocessError):
            incomplete=True
    for bid in dict.fromkeys(bundle_ids):
        if not bid or not re.fullmatch(r'[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+',bid):
            incomplete=True
            continue
        paths=[library/group/bid for group in ('Containers','Application Scripts','Application Support',
                                               'Caches','WebKit','HTTPStorages','Logs')]
        paths.extend([library/'Saved Application State'/(bid+'.savedState'),
                      library/'Preferences'/(bid+'.plist'),library/'HTTPStorages'/(bid+'.binarycookies')])
        for root in roots:
            paths.append(root/bid)
            paths.extend(root/('com.apple.WebKit.'+service+'+'+bid) for service in ('GPU','Networking','WebContent'))
        for path in paths:
            try:
                path.lstat()
            except FileNotFoundError:
                continue
            except OSError:
                incomplete=True
                continue
            try:
                n=int(subprocess.check_output(['/usr/bin/du','-sk',str(path)],timeout=2,
                                              stderr=subprocess.DEVNULL).split()[0])
                size=reports.size(n*1024) if n else 'No allocated blocks'
            except (OSError,ValueError,IndexError,subprocess.SubprocessError):
                incomplete=True
                size='Size unavailable · Check access in Finder'
            lines.append('- '+reports.literal(path)+'   ·   '+size)
    heading='### Data still present' if lines else '### Data check'
    detail='\n'.join(lines) or 'No matches in the locations that could be checked.'
    if incomplete:
        detail+='\n\nSome paths or sizes could not be checked. A container can hold saved games and documents.'
    return (heading+'\n\n'+detail+'\n\nOnly common bundle-ID paths were checked. Review any matches in Finder. '
            'This check never deletes files.'),bool(lines or incomplete)
