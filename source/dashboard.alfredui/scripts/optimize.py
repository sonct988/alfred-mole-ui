"""Mole maintenance review. Only a fresh confirmed preview can start the live command."""
import os, re, subprocess, time, hashlib, shutil
from pathlib import Path
import menu, reports, stream
from selection import result,store,load


def config():
    return Path.home()/'.config/mole/whitelist_optimize'


def fingerprint(exe):
    path=config()
    if not path.exists():
        path=path.with_name('whitelist_checks')
    rules=path.read_bytes() if path.is_file() else b''
    return hashlib.sha256(path.name.encode()+b'\0'+rules+b'\0'+Path(exe).read_bytes()).hexdigest()


def handle(op,token):
    exe=shutil.which('mo',path=menu.PATH_STRING)
    if not exe:
        raise ValueError
    digest=fingerprint(exe)
    args=[exe,'optimize']
    env={k:v for k,v in os.environ.items() if not k.startswith(('MOLE_','SUDO_'))}
    env.update(PATH=menu.PATH_STRING,NO_COLOR='1')
    dry=op=='preview'
    if dry:
        args.append('--dry-run')
        env['MOLE_DRY_RUN']='1'
    elif op!='apply' or load(token,'opt',True)['digest']!=digest:
        raise ValueError
    proc=subprocess.run(args,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                        start_new_session=True,timeout=300 if dry else None)
    log=stream.ANSI.sub('',proc.stdout.decode(errors='replace'))
    complete='Dry Run Complete' in log if dry else 'Optimization Complete' in log
    login_error=('failed to inspect login items' in log.lower() or
                 ('login items audit incomplete' in log.lower() and proc.returncode!=0))
    ok=complete and proc.returncode==0 and not login_error
    count=re.search(r'Would apply (\d+)',log)
    ready=dry and ok and count and int(count[1]) and digest==fingerprint(exe)
    ticket=store(dict(kind='opt',time=time.time(),digest=digest)) if ready else ''
    summary='Maintenance preview' if dry else 'Maintenance results'
    lower=log.lower()
    actions=[]
    if re.search(r'skipped \(whitelisted\):\s*login items', lower):
        actions.append('**Login Items excluded.** To restore this check, run `mo optimize --whitelist` in Terminal, uncheck Login Items and preview again.')
    elif login_error or 'login items unavailable' in lower or 'login items audit incomplete' in lower:
        if 'timed out' in lower or 'time limit' in lower:
            actions.append('**Login Items timed out.** Try Preview tasks again when the Mac is less busy.')
        elif 'audit incomplete' in lower or 'snapshot interrupted' in lower:
            actions.append('**Login Items check interrupted.** Preview again and review entries in System Settings → General → Login Items & Extensions.')
        else:
            actions.append('**Login Items could not be checked.** Check the requesting app’s access to System Events in System Settings → Privacy & Security → Automation, then preview again.')
        actions.append('To exclude this check manually, select Login Items in `mo optimize --whitelist` in Terminal and save. The exclusion persists across Mole runs.')
    elif 'broken login item' in lower:
        actions.append('**Broken login items.** Review the missing apps in System Settings → General → Login Items & Extensions.')
    if 'skipping sudo-required optimizations' in lower:
        actions.append('**Administrator tasks skipped.** Run `mo optimize` in Terminal if you want to authorize those tasks.')
    if actions:
        summary+='   ·   Manual steps'
    elif not ok:
        summary+='   ·   Check warnings'
    sections=[]
    for line in log.splitlines():
        s=line.strip().lstrip('○◎✓ ').strip()
        if not s or s=='Optimize' or s.startswith(('===','Run without','DRY RUN MODE')) or len(set(s))<3:
            continue
        if s.startswith('➤ '):
            sections.append('### '+re.sub(r'[^\w .()-]','',s[2:]))
        else:
            # Alfred prints backslash escapes verbatim. Quote only Markdown-sensitive tokens.
            s=s.lstrip('⚙⊙ ').replace(' | ','   ·   ')
            if s.startswith('Active Whitelist:'):
                codes=s.partition(':')[2].strip().split(',')
                s='Excluded tasks   ·   '+', '.join(code.strip().replace('_',' ').capitalize() for code in codes)
            safe=' '.join(reports.literal(word) if re.search(r'[\x60*_\[\]<>~]',word) else word for word in s.split())
            sections.append('- '+safe)
    note=('Review expires in 5 minutes' if ready else 'Review warnings before retrying' if not ok
          else 'No pending changes' if dry else 'Review the results above')
    heading='## '+summary
    if actions:
        heading+='\n\n'+'\n\n'.join(actions)+'\n\n---'
    return result({'optReport':{'text':heading+'\n\n'+'\n\n'.join(sections).replace('\n\n- ','\n- ')},
                   'optInfo':{'text':summary+('   ·   No optimizations applied' if dry else '')},
                   'optNote':{'text':note},'optApply':{'enabled':bool(ready)}},optReview=ticket)
