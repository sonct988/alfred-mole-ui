"""Only named foreground apps with an explicit cache/log mapping may be asked to quit."""
from pathlib import Path
import subprocess

# Neither paths nor process substrings are passed to the quit helper.
APPS={
    'com.tw93.MoleApp':'Mole', 'com.vng.zalo':'Zalo', 'md.obsidian':'Obsidian',
    'com.microsoft.Excel':'Microsoft Excel', 'com.microsoft.Word':'Microsoft Word',
    'com.microsoft.Powerpoint':'Microsoft PowerPoint','com.microsoft.edgemac':'Microsoft Edge',
    'com.google.Chrome':'Google Chrome','com.brave.Browser':'Brave Browser',
    'com.coccoc.Coccoc':'CocCoc','org.mozilla.firefox':'Firefox',
    'com.c-command.SpamSieve':'SpamSieve','com.colliderli.iina':'IINA',
    'com.github.GitHubClient':'GitHub Desktop','com.getdropbox.dropbox':'Dropbox',
    'app.filmnoir.appstore':'FilmNoir','app.reeder':'Reeder','com.goodnotesapp.x':'Goodnotes',
    'com.anthropic.claudefordesktop':'Claude','ai.elementlabs.lmstudio':'LM Studio',
}
ALIASES={name:bid for bid,name in APPS.items()}
ALIASES.update({'ZaloData':'com.vng.zalo','obsidian':'md.obsidian','Google/Chrome':'com.google.Chrome',
                'BraveSoftware/Brave-Browser':'com.brave.Browser','CocCoc/Browser':'com.coccoc.Coccoc'})


def owner(p):
    if Path.home() not in p.parents:
        return None
    parts=p.relative_to(Path.home()).parts
    if len(parts)<3 or parts[0]!='Library':
        return None
    base=parts[1]
    if base=='Containers':
        if parts[3:] not in (('Data','Library','Caches'),('Data','Library','Logs')):
            return None
    elif base=='Application Support':
        if not set(parts[3:]).intersection(('Cache','Cache_Data','Code Cache','GPUCache','CacheStorage',
                'DawnWebGPUCache','DawnGraphiteCache','GraphiteDawnCache','cache')):
            return None
    elif base not in ('Caches','Logs'):
        return None
    name=parts[2]
    if name in APPS:
        return name
    return ALIASES.get('/'.join(parts[2:4])) or ALIASES.get(name)


def request(bid,count,amount,seconds):
    if bid not in APPS or seconds<5:
        return False
    try:
        answer=subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(Path(__file__).with_name('quit-app.js')),
                               bid,APPS[bid],str(count),amount],capture_output=True,
                              timeout=min(90,seconds),check=True,stdin=subprocess.DEVNULL)
        return answer.stdout.strip()==b'closed'
    except (OSError,subprocess.SubprocessError):
        return False
