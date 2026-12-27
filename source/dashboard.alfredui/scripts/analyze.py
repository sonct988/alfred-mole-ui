"""Mole's measured sizes drive both the folder list and proportional map."""
import json, os, subprocess, tempfile, time
from pathlib import Path
import menu, reports
from selection import identity, store, load, symbol, result

HEAT=['#865C47','#966634','#497348','#955B4C','#58657D','#716078','#476F73','#756957']


def action(token,op,arg):
    return {'type':'script','src':'scripts/work.py','args':['map',op,token,str(arg)],'async':False}


def visit(token,op,arg):
    call=action(token,op,arg)
    call['async']=True
    return [{'type':'json','src':{'update':{'ids':{'mapMain':{'hidden':True},'mapWait':{'hidden':False},
             'navBar':{'hidden':True},'mapWaitTitle':{'text':'Mapping your folders'},
             'mapWaitDetail':{'text':'Reading disk usage…'}},'relayout':True}}},call]


def crumbs(data,token):
    path=data['path']
    parts=[('Volumes','')]
    if path:
        p=Path(path)
        for f in list(reversed(p.parents))+[p]:
            if f==Path('/Volumes') or (f==Path('/') and path.startswith('/Volumes/')):
                continue
            parts.append((f.name or 'Whole Disk',str(f)))
    else:
        parts.extend([('Whole Disk','/'),('Home',str(Path.home()))])
    data['parents']=[p for _,p in parts]
    visible=list(range(len(parts)))
    if len(parts)>4:
        visible=[0,-1,len(parts)-2,len(parts)-1]
    buttons=[]
    for i in visible:
        label,full=parts[i] if i>=0 else ('…',parts[-3][1])
        b={'type':'button','bordered':False,'text':label,'tooltip':full or 'Mounted volumes',
           'font':{'size':12,'weight':'semibold' if full==path else 'regular'},
           'events':[{'triggers':'actioned','action':visit(token,'parent',i if i>=0 else len(parts)-3)}]}
        if i<0:
            b['menu']=[{'text':v[0],'action':visit(token,'parent',j)} for j,v in enumerate(parts) if 0<j<len(parts)-2]
        if buttons:
            buttons.append({'type':'view','layout':'stack','constraints':{'size':{'width':12,'height':32}},
                            'components':[{'type':'imageview','resize':'fit','image':symbol('chevron.right'),
                                           'constraints':{'position':'centre','size':{'width':7,'height':10}}}]})
        b['constraints']={'size':{'width':min(98,26+len(label)*7),'height':32}}
        buttons.append(b)
    return {'type':'view','layout':'inline','direction':'horizontal','components':buttons,
            'constraints':{'region':'centre','position':'left','stretch':'horizontal'}}


def treemap(rows,token,width=530,height=420):
    if not rows:
        return {'type':'label','text':'No measured sizes','textalign':'centre'}
    total=sum(r['bytes'] for r in rows)
    if len(rows)==1 or width<72 or height<40:
        r=rows[0]
        many=len(rows)>1
        name=str(len(rows))+' smaller items' if many else r['name']
        amount=reports.size(total)
        detail=name+' · '+amount
        title={'type':'label','text':name,'font':{'size':12,'weight':'semibold'},'textalign':'centre',
               'linebreak':'truncatetail','colour':'#FFFFFF','constraints':{'region':'top','size':{'height':18}}}
        caption=dict(title,text=amount,font={'size':11},constraints={'region':'bottom','size':{'height':16}})
        children=[]
        if width>=53 and height>=21:
            children.append({'type':'view','layout':'border','components':[title,caption] if height>=38 else [dict(title,constraints={'region':'centre'})],
                             'constraints':{'position':'centre','stretch':'horizontal','size':{'height':36 if height>=38 else 18}}})
        button={'type':'button','bordered':False,'text':'','tooltip':detail,'accessibility':{'label':detail}}
        if not many:
            button['events']=[{'triggers':'actioned','action':visit(token,'visit',r['key'])}]
            button['events'][0]['action'][0]['src']['update']['ids']['mapWaitDetail']['text']=r['path']
            button['menu']=[{'text':text,'action':action(token,op,r['key'])} for text,op in [('Copy Path','copy'),('Open in Finder','finder')]]
            if r.get('identity'):
                button['menu'].append({'text':'Move to Trash…','action':action(token,'reviewItem',r['key'])})
        else:
            button['events']=[{'triggers':'actioned','action':{'type':'function','src':'entries','args':'scrollbottom'}}]
        return {'type':'view','layout':'stack','background':HEAT[int(r['key'])%len(HEAT)] if not many else '#64636B',
                'cornerradius':6,'components':children+[button]}
    acc=0
    for split,r in enumerate(rows[:-1],1):
        acc+=r['bytes']
        if acc>=total/2 or abs(2*acc-total)<=abs(2*(acc+rows[split]['bytes'])-total):
            break
    fraction=acc/total
    horizontal=width>height
    children=[]
    for i,(group,weight) in enumerate(((rows[:split],fraction),(rows[split:],1-fraction))):
        child=treemap(group,token,width*weight if horizontal else width,height if horizontal else height*weight)
        child['constraints']={'size':{'width':1,'height':1},'grid':{'col':i if horizontal else 0,'row':0 if horizontal else i,
                              'colweight':weight if horizontal else 1.,'rowweight':1. if horizontal else weight}}
        children.append(child)
    return dict(type='view',layout='flex',cols=2 if horizontal else 1,rows=1 if horizontal else 2,components=children,spacing=3)


def cell(row,total):
    p=row['path']
    ratio=(row['bytes']/total*100) if total else 0
    return {'uid':row['key'],'key':row['key'],'name.text':row['name'],'name.tooltip':p,'drill.tooltip':p,
            'detail.text':reports.size(row['bytes'])+f'   ·   {ratio:.1f}%'+('  ·  Partial' if row['partial'] else ''),
            'badge.image':{'type':'fileicon','src':p},'choose.image':symbol('checkmark.square.fill' if row['picked'] else 'square'),
            'choose.hidden':not bool(row['identity'])}


def selection(data):
    rows=[r for r in data['rows'] if r['picked']]
    text=reports.size(sum(r['bytes'] for r in rows))
    return {'mapTrash':{'enabled':bool(rows)},'mapCount':{'text':f'{len(rows)} selected   ·   {text}' if rows else 'Check items to move them to Trash'}}


def scan(target,highlight="",fresh=False):
    path=Path(target).expanduser() if target else None
    if path:
        if not path.is_absolute() or not path.is_dir():
            raise ValueError
        args=['mo','analyze','--json',str(path)]
        if fresh:
            # Mole 1.76 resolves its analyzer cache under HOME. Isolate this child
            # only, leaving the user's cache and the workflow's HOME untouched.
            with tempfile.TemporaryDirectory(prefix='mole-rescan-') as scratch:
                source=json.loads(menu.shell(args,timeout=900,env_extra={'HOME':scratch}))
        else:
            source=json.loads(menu.shell(args,timeout=180))
        entries=source.get('entries') or []
        partial=source.get('scan_status')!='complete'
    else:
        entries=[dict(path=v['mount'],name=v['name'],size=v['used']) for v in menu.mounted_volumes(False)
                 if v['mount']=='/' or v['mount'].startswith('/Volumes/')]
        partial=False
    rows=[]
    for e in sorted(entries,key=lambda e:e.get('size') or 0,reverse=True):
        p=Path(e.get('path') or '')
        if not p.is_absolute() or (path and p.parent!=path):
            continue
        rows.append(dict(name=p.name or '/' if path else e['name'],bytes=max(0,e.get('size') or 0),path=str(p),
                         key=str(len(rows)),partial=e.get('scan_status')=='partial',picked=False,
                         identity=identity(str(p),'map') if path else None))
    total=sum(r['bytes'] for r in rows)
    data=dict(kind='map',path=target,rows=rows,time=time.time(),total=total)
    import secrets
    token=secrets.token_hex(16)
    trail=crumbs(data,token)
    token=store(data,token)
    tiles=treemap([r for r in rows if r['bytes']],token)
    tiles['constraints']={'region':'centre'}
    count='1 item' if len(rows)==1 else f'{len(rows)} items'
    info=(f'{count}   ·   {reports.size(total)}'+('   ·   Partial' if partial else '') if path else f'{len(rows)} mounted volumes   ·   Used per volume')
    if path and isinstance(source.get('duration_ms'),(int,float)) and source['duration_ms']>=0:
        info+=f"   ·   {source['duration_ms']/1000:.2f} s"
    ids={'mapInfo':{'text':info},'mapQuery':{'text':''},'entries':{'data':{'src':[cell(r,total) for r in rows]}},**selection(data)}
    selected=next((r for r in rows if r['path']==highlight),None)
    if selected:
        ids['entries']['select']=selected['key']
    if target=='/':
        ids['mapInfo']['text']='Whole Disk   ·   '+info
    if path:
        ids['mapInfo']['text']+=('   ·   Fresh scan' if fresh else '')+'   ·   ⌘R rescan without cache'
    else:
        ids['mapInfo']['text']+='   ·   Choose a volume to scan   ·   ⌘R refresh list'
    out=result(ids,mapSession=token)
    out['replace']={'ids':{'diskMap':tiles,'crumbs':trail}}
    if not selected:
        out['functions']={'ids':{'entries':'scrolltop'}}
    return out


def handle(op,token,arg=''):
    if op=='refresh' and not token:
        return scan('')
    try:
        data=load(token,'map')
    except (ValueError,FileNotFoundError):
        if op=='refresh':
            return scan('')
        raise
    if op=='parent':
        return scan(data['parents'][int(arg)])
    if op=='refresh':
        return scan(data['path'],fresh=True)
    if not arg.isdigit():
        raise ValueError
    row=data['rows'][int(arg)]
    p=Path(row['path'])
    if op=='reviewItem':
        if not row['identity']:
            return result({'mapInfo':{'text':'Protected or unavailable. This item cannot be moved.'}})
        # A context action must never include previously checked siblings.
        from selection import review
        single=dict(data,rows=[dict(row,picked=True)])
        return review('map',store(single))
    if op=='copy':
        return {'copy':{'type':'text','src':str(p)}}
    if op=='finder' or (op=='visit' and not p.is_dir()):
        subprocess.run(['/usr/bin/open','-R',str(p)],check=True,timeout=10)
        return {}
    if op=='visit':
        return scan(str(p))
    if op=='toggle' and row['identity']:
        row['picked']=not row['picked']
        store(data,token)
        ids=selection(data)
        ids['entries']={'data':{'modify':{'replace':{'srcmap':{arg:cell(row,data['total'])}}}},'select':arg}
        return result(ids)
    raise ValueError
