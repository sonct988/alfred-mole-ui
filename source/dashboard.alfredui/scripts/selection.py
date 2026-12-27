"""Local, short-lived lists. UI events carry opaque indices, never deletion paths."""
import json, os, re, secrets, stat, subprocess, tempfile, time
from pathlib import Path
import menu, reports, care, recommended, targets, quit_apps


def cache(token):
    if not re.fullmatch('[a-f0-9]{32}',token):
        raise ValueError
    root=menu.cpu_status.workflow_cache()/'console-lists'
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    return root/token


def store(data,token=None):
    dst=cache(token or secrets.token_hex(16))
    with tempfile.NamedTemporaryFile(mode='w',dir=dst.parent,delete=False) as tmp:
        json.dump(data,tmp)
    os.replace(tmp.name,dst)
    if not token or (data.get('kind')=='map' and not any(row['picked'] for row in data['rows'])):
        for item in dst.parent.iterdir():
            try:
                if re.fullmatch('[a-f0-9]{32}',item.name) and time.time()-item.stat().st_mtime>3600:
                    item.unlink()
            except OSError:
                pass
    return dst.name


def load(token,kind,consume=False):
    src=cache(token)
    data=json.loads(src.read_text())
    if data['kind']!=kind or not 0<=time.time()-data['time']<(300 if consume else 3600):
        raise ValueError
    if consume:
        src.unlink()
    return data


def identity(name,kind):
    """Protect roots, other users, links, app bundles and system locations."""
    home=Path.home()
    p=Path(name)
    try:
        if not p.is_absolute() or p.resolve(strict=True)!=p or os.path.ismount(p) or not all(c.isprintable() for c in name):
            return None
        st=p.lstat()
        if not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)) or st.st_uid!=os.getuid():
            return None
        if not os.access(p.parent,os.W_OK) or any(part in ('.Trash','.Trashes','.TimeMachine','.Snapshots','.Spotlight-V100','.fseventsd') or part.lower().endswith('.app') for part in p.parts):
            return None
        if kind=='clean':
            if (p in menu.cpu_status.workflow_cache().parents or p==menu.cpu_status.workflow_cache()
                    or menu.cpu_status.workflow_cache() in p.parents or not recommended.safe_path(p)
                    or (stat.S_ISREG(st.st_mode) and st.st_nlink!=1)):
                return None
            if not (targets.kind(p) or any(root in p.parents for root in (home/'Library/Caches',home/'Library/Logs',home/'.cache')) or care.special(p)):
                return None
        elif kind=='map':
            if home in p.parents:
                rel=p.relative_to(home)
                if rel.parts[0] in ('Library','.ssh','.gnupg','.config','.aws') or (len(rel.parts)==1 and p.is_dir() and rel.name in ('Desktop','Documents','Downloads','Pictures','Movies','Music','Public','Applications')):
                    return None
            elif not (len(p.parts)>3 and p.parts[1]=='Volumes' and os.path.ismount(Path('/Volumes')/p.parts[2])):
                return None
        else:
            return None
        return [st.st_dev,st.st_ino,st.st_mode,st.st_size,st.st_mtime_ns]
    except (OSError,RuntimeError,ValueError):
        return None


def symbol(name):
    return dict(type='symbol',src=name,size={'width':17,'height':17})


def result(ids,**variables):
    return {'variables':variables,'update':{'ids':ids,'relayout':True}}


def validated(data,pending=None):
    kind=data['kind']
    if kind=='clean':
        import clean
        if time.time()-data['time']>=300 or data['digest']!=clean.snapshot()[1]:
            raise ValueError
    rows=[r for r in data['rows'] if r.get('picked')]
    names={Path(r['path']) for r in rows}
    if not rows or len(names)!=len(rows):
        raise ValueError
    changed=set()
    for row in rows:
        p=Path(row['path'])
        current=identity(str(p),kind)
        if any(a in names for a in p.parents) or not row.get('identity') or not current:
            raise ValueError
        if row['identity']!=current:
            # A running app may write its cache before review. Never relax
            # identity at commit or for a different inode, owner or file type.
            if (kind!='clean' or pending is None or current[:3]!=row['identity'][:3]
                    or not row.get('hint','').startswith('Quit ') or not quit_apps.owner(p)):
                raise ValueError
            changed.add(str(p))
    if kind=='clean':
        if not data.get('guarded') or data.get('selectionPolicy')!=4:
            raise ValueError
        projects={Path(r['path']) for r in rows if r['group']==care.PURGE}
        if projects and not projects<=care.purge(clean.protected()):
            raise ValueError
        import extended,inventory
        patterns=list(extended.rules(clean.protected()))
        for r in rows:
            p=Path(r['path'])
            if (r['group'] in inventory.OBSERVE+(extended.LEFT,extended.INSTALL)
                    or any(extended.excluded(q,patterns) for q in targets.paths(p))
                    or (targets.kind(p) and (r.get("manual") or r.get("extra")))
                    or (not r.get('manual') and not recommended.unchanged(r))):
                raise ValueError
        reasons=care.check(rows)
        if len(reasons)!=len(rows):
            raise ValueError
        for row,reason in zip(rows,reasons):
            if not reason:
                if row['path'] in changed:
                    raise ValueError
                continue
            bid=quit_apps.owner(Path(row['path']))
            if pending is None or not bid or reason!='Quit '+quit_apps.APPS[bid]:
                raise ValueError
            pending.setdefault(bid,[]).append(row)
        if data['digest']!=clean.snapshot()[1] or time.time()-data['time']>=300:
            raise ValueError
    return rows


def resolve_apps(data,token,pending,query=''):
    """A review may request normal quits. Commit never prompts or adds paths."""
    import clean, extended
    original_rows=[r.copy() for r in data["rows"]]
    before=clean.list_cells(data,query)
    skipped=[]
    for bid,items in pending.items():
        remaining=300-(time.time()-data['time'])
        if remaining<5 or data['digest']!=clean.snapshot()[1]:
            raise ValueError
        amount=reports.size(sum(r['bytes'] for r in items))
        consent=quit_apps.request(bid,len(items),amount,remaining)
        for row in items:
            path=Path(row['path'])
            current=identity(str(path),'clean') if consent else None
            # Quit can flush caches. Only the very same object may be measured anew.
            if current and current[:3]==row['identity'][:3]:
                size=extended.measure((path,'',False))
                stamp=None if row.get('manual') else recommended.snapshot(path)
                if size and (row.get('manual') or stamp):
                    row.update(identity=current,bytes=size,detail=reports.size(size),
                               hint='Individual' if row.get('manual') else 'Recommended')
                    if stamp:
                        row['quickStamp']=stamp
                    continue
            row['picked']=False
            skipped.append(quit_apps.APPS[bid])
            if consent:
                row.update(identity=None,hint='Rescan')
    # Reopened apps, helpers and open files cannot inherit permission to move.
    stayed=[r for items in pending.values() for r in items if r['picked']]
    if stayed:
        flags=care.check(stayed)
        if len(flags)!=len(stayed):
            raise ValueError
        for row,reason in zip(stayed,flags):
            if reason:
                skipped.append(quit_apps.APPS[quit_apps.owner(Path(row['path']))])
                row.update(identity=None,picked=False,hint='Still busy' if reason.startswith('Quit ') else reason)
    if load(token,'clean')['rows']!=original_rows:
        raise ValueError
    store(data,token)
    ids=clean.render(data,token,before=before,query=query)['update']['ids']
    return sorted(set(skipped)),ids


def offline_count(rows):
    return sum(any(part.casefold()=='cachestorage' for part in Path(row['path']).parts) for row in rows)


def review(kind,token,query=''):
    data=load(token,kind)
    pending={}
    rows=validated(data,pending)
    skipped,ids=resolve_apps(data,token,pending,query) if pending else ([],{})
    if skipped and not any(r['picked'] for r in data['rows']):
        ids['cleanInfo']['text']='Skipped '+', '.join(skipped)+'. No items left to move.'
        return result(ids,cleanReview='')
    if pending:
        rows=validated(data)
    total=reports.size(sum(r['bytes'] for r in rows))
    offline=offline_count(rows) if kind=='clean' else 0
    ticket=store(dict(kind='review-'+kind,source=token,time=time.time(),rows=rows))
    lines=['## Move to Trash',f'**{len(rows)} selected**   ·   ≈ {total}',
           'Includes all contents of selected folders. Space is reclaimed when you empty the Trash.']
    if kind=='clean':
        ids.update(cleanGo={'hidden':bool(offline)},cleanGoOffline={'hidden':not offline})
        if skipped:
            lines.append('**Skipped** · '+', '.join(skipped))
        quick=sum(not r.get('manual') for r in rows)
        if quick:
            lines.append(f'**Mole Clean** · {quick} recommended. Caches may rebuild and older logs may be lost.')
        warnings={care.AERIAL:'macOS may download these videos again. Change any selected screen saver first.',
                  care.PURGE:'Reinstall dependencies or rebuild these projects before using them again.'}
        for group,msg in warnings.items():
            if any(r['group']==group for r in rows):
                lines.append('**'+group+'**  '+msg)
        if offline:
            lines.insert(2,f'**Offline website data** · {offline} selected CacheStorage folders. '
                           'Sites may lose offline content. Sync your work before continuing.')
        if any('/pending/' in r['path'] for r in rows):
            lines.append('Pending updates may need to download again.')
    lines.extend('- '+reports.literal(r['path'])+'   ·   '+reports.size(r['bytes']) for r in rows)
    return result({**ids,kind+'Main':{'hidden':True},kind+'Plan':{'hidden':False},
                   kind+'Report':{'text':'\n\n'.join(lines)}},**{kind+'Review':ticket})


def commit(kind,token,offline_acknowledged=False):
    ticket=load(token,'review-'+kind,True)
    data=load(ticket['source'],kind)
    rows=validated(data)
    if (rows!=ticket['rows'] or (kind=='clean' and bool(offline_count(rows))!=offline_acknowledged)
            or not Path('/usr/bin/trash').is_file()):
        raise ValueError
    cache(ticket['source']).unlink()
    moved=0
    for row in rows:
        name=row['path']
        if kind=='clean':
            import clean
            if (time.time()-data['time']>=300 or data['digest']!=clean.snapshot()[1]
                    or (not row.get('manual') and not recommended.unchanged(row))):
                break
        if identity(name,kind)!=row['identity']:
            break
        try:
            done=subprocess.run(['/usr/bin/trash',name],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,timeout=40)
            if done.returncode or os.path.lexists(name):
                break
        except (OSError,subprocess.TimeoutExpired):
            break
        moved+=1
    ids={kind+'Info':{'text':f'Moved {moved} of {len(rows)} to Trash. '+('Check remaining items and rescan.' if moved<len(rows) else 'Rescan to update sizes.')},
         kind+'Trash':{'enabled':False},kind+'Count':{'text':'Selection cleared'},
         ('groups' if kind=='clean' else 'entries'):{'data':{'src':[]}}}
    out=result(ids,**{kind+'Review':'',kind+'Session':''})
    if kind=='clean':
        ids.update(cleanClear={'enabled':False},cleanRecommended={'enabled':False})
    if kind=='map':
        # Keep only the location after Trash. Refresh must not revive checked rows.
        folder=data.get('path','')
        out['variables']['mapSession']=store(dict(kind='map',time=time.time(),path=folder,rows=[],parents=[]))
        ids['mapCount']['text']='⌘R to rescan this folder without cache'
        out['replace']={'ids':{'diskMap':{'type':'view','constraints':{'region':'centre'}},
                               'crumbs':{'type':'view','constraints':{'region':'centre'}}}}
    return out
