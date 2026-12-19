#!/usr/bin/env python3
"""Entry point for Clean, Analyze and Optimize actions."""
import sys,json
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import analyze, clean, optimize, selection


def main(kind,op,token='',arg='',query=''):
    busy=op in ('recommended','parent','refresh','visit','scan','preview','apply','commit')
    try:
        if kind=='opt':
            out=optimize.handle(op,token)
        elif kind in ('clean','map') and op=='review':
            out=selection.review(kind,token,arg)
        elif kind in ('clean','map') and op=='commit':
            out=selection.commit(kind,token,kind=='clean' and arg=='offline')
        elif kind=='clean':
            out=clean.handle(op,token,arg,query)
        else:
            out={'map':analyze}[kind].handle(op,token,arg)
    except Exception as exc:
        print(type(exc).__name__,file=sys.stderr)
        text={'commit':'Movement not verified. Check the Trash and rescan.',
              'refresh':'Could not rescan. Previous values may be stale. Check access and retry.',
              'review':'Items changed or review expired. Rescan to continue.',
              'scan':'No fresh preview. Check Mole and file permissions, then rescan.',
              'apply':'Apply not verified. Review Mole history and preview again.',
              'preview':'Could not collect the preview. Check Mole and retry.'}.get(op,'Choose a readable item or refresh this view.')
        ids={kind+'Info':{'text':text}}
        if kind=='clean' and op=='review':
            ids['cleanInfo']['text']='Preview expired, changed or in use. Quit related apps, then rescan.'
        if kind=='clean' and op=='empty':
            ids.update(rulesText={'text':'## Emptying not verified\n\nCheck Finder, Automation access and Trash contents. Scan again before retrying.'},emptyAll={'enabled':False})
        if kind=='opt':
            ids.update(optApply={'enabled':False})
        if kind=='clean' and op=='scan':
            ids.update(cleanRecommended={'enabled':False},cleanClear={'enabled':False},groups={'data':{'src':[]}},cleanTrash={'enabled':False},cleanCount={'text':'No active preview'})
        out=selection.result(ids)
    if kind=='clean' and op=='review':
        ids=out['update']['ids']
        ids.update(cleanWait={'hidden':True},navBar={'hidden':False})
        ids.setdefault('cleanMain',{'hidden':False})
    if busy:
        out.setdefault('update',{}).setdefault('ids',{}).update({kind+'Wait':{'hidden':True},kind+'Main':{'hidden':False},'navBar':{'hidden':False}})
        out['update']['relayout']=True
        out['pulse']={'interval':0}
    return out


if __name__=='__main__':
    print(json.dumps(main(*sys.argv[1:]),ensure_ascii=False))
