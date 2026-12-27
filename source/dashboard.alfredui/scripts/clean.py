#!/usr/bin/env python3
"""Group the dry-run report and expose eligible Trash selections."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
import subprocess

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
import reports, stream, extended, care, inventory, recommended, targets
from selection import store, load, result, identity
from clean_groups import FIRST_PAGE, MORE_ROWS, Group, bulk_rows, group_tree, list_cells

REPORT=Path.home()/".config/mole/clean-list.txt"
RULES=REPORT.with_name("whitelist")


def protected():
    if RULES.is_symlink():
        raise ValueError
    return RULES.read_text(errors="replace") if RULES.exists() else ""


def snapshot():
    if REPORT.is_symlink() or REPORT.stat().st_uid!=os.getuid():
        raise ValueError
    raw=REPORT.read_bytes()
    return raw.decode(errors="replace"),hashlib.sha256(raw+b"\0"+protected().encode()+b"\0"+json.dumps(care.config()).encode()).hexdigest()


def show_rules():
    paths=[s.strip() for s in protected().splitlines() if s.strip() and not s.strip().startswith("#")]
    text=["## Protected paths",f"**{len(paths)} saved rules**   ·   Read only",
          "Clean & Purge respects saved exclusions. Aerial videos have a separate per-file option. Edit exclusions with `mo clean --whitelist`.",
          "### ~/.config/mole/whitelist","\n".join("- "+reports.literal(s) for s in paths) or "No custom rules saved."]
    return {"update":{"relayout":True,"ids":{"rulesPanel":{"hidden":False},"cleanMain":{"hidden":True},
            "rulesText":{"text":"\n\n".join(text)}}}}


def parse(raw,digest,notes):
    rows=[]
    group='Other'
    seen=set()
    for line in raw.splitlines():
        if line.startswith('=== ') and line.endswith(' ==='):
            group=line[4:-4]
        elif line.startswith(('/','~/')):
            name,sep,detail=line.rpartition('  # ')
            if not sep or name in seen:
                continue
            seen.add(name)
            p=str(targets.canonical(Path(name).expanduser()))
            nested=', counted under ' in detail
            measured=reports.amount(detail)
            eligible=identity(p,'clean') if not nested and measured is not None else None
            hint='Included in parent' if nested else ('Review only' if not eligible else '')
            rows.append(dict(path=p,bytes=0 if nested else measured or 0,group=group,identity=eligible,
                             picked=False,detail=reports.size(measured) if measured is not None else detail.split(',')[0],hint=hint))
    # Never offer an ancestor and its descendant independently.
    candidates={Path(r['path']) for r in rows if r['identity']}
    for r in rows:
        if any(a in candidates for a in Path(r['path']).parents):
            r.update(identity=None,bytes=0,hint='Included in parent')
    for line in notes:
        rows.append(dict(path=line,bytes=0,group='Skipped and protected',identity=None,picked=False,detail='',hint='Reported by Mole'))
    return dict(kind='clean',time=time.time(),rows=rows,groups=list(dict.fromkeys(r['group'] for r in rows)),
                digest=digest,expanded=[],estimate=next((l[21:].strip() for l in raw.splitlines() if l.startswith('# Potential cleanup:')),'—'))


def delta(before,after,anchor):
    # Stable uids let Alfred keep the viewport and search field in place.
    old={c['uid']:c for c in before}
    new={c['uid']:c for c in after}
    changes={}
    replaced={k:c for k,c in new.items() if k in old and c!=old[k]}
    if replaced:
        changes['replace']={'autoselect':False,'srcmap':replaced}
    added=[c for k,c in new.items() if k not in old]
    if added:
        changes['insert']={'uid':anchor,'position':'after','autoselect':False,'src':added}
    removed=[k for k in old if k not in new]
    if removed:
        changes['delete']={'autoselect':False,'uids':removed}
    return changes


def render(data,token,selected='',before=None,query='',reset_query=True,groups=None):
    rows=data['rows']
    cells=list_cells(data,query,groups)
    chosen=[r for r in rows if r['picked']]
    visible={cell['uid'] for cell in cells}
    hidden=sum(r['picked'] and str(i) not in visible for i,r in enumerate(rows))
    amount=reports.size(sum(r['bytes'] for r in chosen))
    possible=reports.size(sum(r['bytes'] for r in rows if r['identity']))
    quick=[r for r in rows if r['identity'] and not r.get('manual')]
    quick_size=reports.size(sum(r['bytes'] for r in quick))
    estimate=reports.amount(data['estimate'])
    summary=f'Mole CLI {reports.size(estimate) if estimate is not None else "—"}   ·   Additional {reports.size(data.get("additional",0))}   ·   {possible} selectable   ·   {quick_size} recommended'
    if data.get('checkErrors'):
        summary+='   ·   '+', '.join(data['checkErrors'])+'   ·   Scan again'
    elif data.get('incomplete'):
        missing=[r.get('title') for r in rows if r['detail']=='Size unavailable']
        summary+='   ·   '+(missing[0]+' unavailable' if len(missing)==1 and data['incomplete']==[inventory.MANAGED] else 'Partial scan')
    quitting=len({r['hint'] for r in chosen if r['hint'].startswith('Quit ')})
    notice=f'   ·   {hidden} hidden' if hidden else ''
    if quitting:
        notice+=f'   ·   Ask to quit {quitting}'
    ids={'cleanClear':{'enabled':bool(chosen)},'cleanRecommended':{'enabled':bool(quick) and data.get('selectionPolicy')==4 and time.time()-data['time']<300,
        'tooltip':f'Replace all checks with {len(quick)} verified items ({quick_size}), including hidden rows. Mole Clean caches, temporary files and logs. Logs must be at least 24 hours old. Review before moving.'},'groups':{'data':{'src':cells}},'cleanCount':{'text':f'{len(chosen)} checked   ·   {amount}{notice}   ·   5 min'},
         'cleanTrash':{'enabled':bool(chosen),'text':'Move to Trash…' if not chosen else ('Review & quit…' if quitting else 'Move '+amount+' to Trash…')},
         'cleanInfo':{'text':summary,'tooltip':('Could not fully measure '+', '.join(data['incomplete']) if data.get('incomplete') else 'Additional excludes overlaps and size-only system, management and Trash groups')}}
    changes={}
    if before is not None:
        changes=delta(before,cells,selected)
        if changes:
            ids['groups']={'data':{'modify':changes}}
        else:
            ids.pop('groups')
    elif reset_query:
        ids['cleanQuery']={'text':''}
    # Anchor the visible row the user pressed. An empty select scrolls to
    # row zero on Alfred 6.0.6, even when empty selection is allowed.
    if selected in visible and 'groups' in ids:
        ids['groups']['select']=selected
    return result(ids,cleanSession=token) if before is None and reset_query else {'update':{'ids':ids,'relayout':False}}


def trash_state():
    folder=Path.home()/'.Trash'
    if not extended.plain(folder) or folder.stat().st_uid!=os.getuid():
        raise ValueError
    st=folder.stat()
    return [st.st_dev,st.st_ino,st.st_mtime_ns]


def trash_review(data,token,row):
    if row['path']!=str(Path.home()/'.Trash') or data.get('selectionPolicy')!=4:
        raise ValueError
    if not 0<=time.time()-data['time']<300:
        raise ValueError
    state=trash_state()
    locked=extended.excluded(Path.home()/'.Trash',list(extended.rules(protected())))
    ticket='' if locked else store(dict(kind='empty-trash',source=token,state=state,time=time.time()))
    text=('## Review Trash\n\nLocal Trash at scan time · **'+row['detail']+'**\n\n'
          'Open Trash in Finder to inspect items first. Restore anything you want to keep.\n\n'
          '**Empty All Trash** permanently deletes everything in Finder’s Trash, including items on connected volumes. '
          'The local estimate excludes those volumes. Clean checkboxes have no effect here. '
          'This approval expires in one minute.')
    if locked:
        text+='\n\n**Protected path** · Emptying is disabled because the local Trash overlaps an exclusion.'
    return result({'rulesPanel':{'hidden':False},'cleanMain':{'hidden':True},'rulesText':{'text':text},
                   'trashOptions':{'hidden':False},'emptyAll':{'enabled':not locked}},emptyTicket=ticket)


def empty_trash(token):
    ticket=load(token,'empty-trash',True)
    data=load(ticket['source'],'clean')
    if (not 0<=time.time()-ticket['time']<60 or time.time()-data['time']>=300
            or data.get('selectionPolicy')!=4 or trash_state()!=ticket['state']
            or extended.excluded(Path.home()/'.Trash',list(extended.rules(protected())))):
        raise ValueError
    # Use Finder's own operation. Never recurse through paths or accept a path from the UI.
    subprocess.run(['/usr/bin/osascript','-e','tell application "Finder" to empty trash'],
                   check=True,capture_output=True,timeout=120)
    return result({'rulesText':{'text':'## Finder processed the request\n\nCheck Finder and scan again to refresh sizes.'},
                   'emptyAll':{'enabled':False},'cleanInfo':{'text':'Check Trash in Finder and rescan.'}},emptyTicket='')


def handle(op,token,arg='',query=''):
    if op=='rules':
        view=show_rules()
        view['update']['ids']['trashOptions']={'hidden':True}
        return view
    if op=='empty':
        return empty_trash(token)
    if op=='finder':
        subprocess.run(['/usr/bin/open','trash://'],check=True,timeout=8)
        return {}
    if op=='scan':
        before=REPORT.stat().st_mtime_ns if REPORT.exists() else None
        config=protected()
        if REPORT.is_symlink():
            raise ValueError
        started=time.time()
        rc,log=stream.run(token,True)
        if rc or 'Dry run complete' not in log or config!=protected() or REPORT.stat().st_mtime_ns==before:
            raise ValueError
        raw,digest=snapshot()
        if '# Potential cleanup:' not in raw or '# Items:' not in raw:
            raise ValueError
        data=parse(raw,digest,stream.exclusions(log))
        status=stream.file(token)
        def progress(group,step,count):
            with os.fdopen(os.open(status,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600),'w') as handle:
                handle.write(f'{started}\nExtra scan · {step}/{count}\n{group}')
        try:
            extended.extend(data,config,progress)
        finally:
            status.unlink(missing_ok=True)
        if digest!=snapshot()[1]:
            raise ValueError
        return render(data,store(data))
    if op=='filter' and not token:
        return {}
    data=load(token,'clean')
    if op=='filter':
        return render(data,token,query=arg,reset_query=False)
    groups=group_tree(data)
    before=list_cells(data,query,groups)
    anchor=arg
    if op in ('clear','recommended'):
        for r in data['rows']:
            r['picked']=bool(op=='recommended' and r['identity'] and not r.get('manual'))
        if op=='recommended' and any(r['picked'] for r in data['rows']):
            from selection import validated
            try:
                if data.get('selectionPolicy')!=4:
                    raise ValueError
                validated(data,pending={})
            except (OSError,ValueError,subprocess.SubprocessError):
                for r in data['rows']:
                    r['picked']=False
                store(data,token)
                out=render(data,token,before=before,query=query,groups=groups)
                ids=out['update']['ids']
                ids['cleanInfo']['text']='Safety check changed. Selection cleared. Quit related apps and rescan.'
                ids['cleanRecommended']['enabled']=False
                return out
    elif op in ('expand','disclose') and arg.isdigit() and data['rows'][int(arg)]['group'] in inventory.OBSERVE:
        row=data['rows'][int(arg)]
        if row['group']==inventory.APPS:
            app,rel=inventory.VENDORS[row['title']]
            if Path(row['path'])!=Path.home()/rel:
                raise ValueError
            subprocess.run(['/usr/bin/open',str(Path('/Applications')/app)],timeout=10,check=True)
            return {}
        if row['group']==inventory.TRASH:
            if row['detail']=='Size unavailable':
                return handle('finder',token)
            return trash_review(data,token,row)
        if op=='disclose':
            if row['path'] not in {str(p) for p,_ in inventory.observed(row['group'],Path.home())}:
                raise ValueError
            subprocess.run(['/usr/bin/open','-R',row['path']],check=True,timeout=10)
        return {}
    elif op=='disclose' and arg.isdigit():
        row=data['rows'][int(arg)]
        p=Path(row['path'])
        if not row['detail'] or not p.is_absolute() or not extended.plain(p):
            raise ValueError
        subprocess.run(['/usr/bin/open','-R',str(p)],timeout=10,check=True)
        return {}
    elif arg.startswith(('g','s','p')):
        if arg.startswith('p') and op in ('expand','disclose'):
            position=next((i for i,cell in enumerate(before) if cell['uid']==arg),0)
            if not position:
                return {}
            key=arg[1:]
            limits=data.setdefault('pageLimits',{})
            limits[key]=limits.get(key,FIRST_PAGE)+MORE_ROWS
            # Keep the last visible row in place when the page action moves or disappears.
            anchor=before[position-1]['uid']
        else:
            sections={group.key:group for group in groups}
            sections.update({child.key:child for group in groups for child in group.children
                             if isinstance(child,Group)})
            group=sections[arg]
            if op in ('expand','disclose'):
                expanded=data['expanded']
                if arg in expanded:
                    expanded.remove(arg)
                else:
                    expanded.append(arg)
            elif op=='toggle':
                targets=bulk_rows(group)
                checked=not all(r['picked'] for r in targets)
                for r in targets:
                    r['picked']=checked
            else:
                return {}
    elif arg.isdigit():
        r=data['rows'][int(arg)]
        if r['identity'] and op=='toggle':
            r['picked']=not r['picked']
    else:
        raise ValueError
    store(data,token)
    return render(data,token,anchor,before,query,groups=groups)
