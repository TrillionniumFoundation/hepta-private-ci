"""Ordered object lists. Model functions never receive a path or object id."""
from pathlib import Path
import sys
import json
import numpy as np

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'causal_operand_20261229'
sys.path.insert(0,str(PREV))
from operand import (POOL,REF,REPO,prior_contexts,load,save,verified,events,features,
                     check,pack,unpack,train_data,masked)
from corpus import similarity


def register():
    earlier=[load(p/'sources.json') for p in (POOL,PREV)]
    used={b for meta in earlier for _,b,_ in meta['files']}
    check(len(used)==128,'earlier slice')
    eligible=[r[:3] for r in earlier[0]['candidates'] if r[-1]=='unselected' and r[1] not in used]
    selected=sorted(eligible,key=lambda r:r[0])
    check(len(set(r[1] for r in selected))==len(selected)==147,'residual set')
    return dict(repo=REPO,commit=REF,files=selected)


def cached(path,name,blob,size):
    data=verified(path,name,blob,size).decode()
    try:
        rows=events(data)
    except ValueError:
        return None,[]
    return rows,features(data,rows)


def build_support(raw,out):
    known=load(POOL/'data/events.json')
    panel={}
    x=[]
    for name,b,n in load(POOL/'sources.json')['files']:
        rows,side=cached(raw,name,b,n)
        if name in known:
            check(rows==known[name],'first panel')
        panel[name]=rows
        x+=side
    out.mkdir(exist_ok=False)
    save(out/'events.json',panel)
    pack(out/'features.npz',x)


def support():
    records=[]
    for i,p in enumerate((HERE/'first',PREV/'data')):
        rows=load(p/'events.json')
        meta=load((POOL,PREV)[i]/'sources.json')
        check(list(rows)==[r[0] for r in meta['files']] and len(rows)==64,'support order')
        data=unpack(p/'features.npz',{k:v for k,v in rows.items() if v})
        seq=iter(data)
        for name,stream in rows.items():
            records.append((name,*next(seq)) if stream else (name,[],[]))
    return records


def references():
    old=load(HERE/'earlier.json')
    for name,rows,x in support():
        old['known/'+name]=list(masked(rows))
    return {k:tuple(v) for k,v in old.items() if len(v)>=8}


def audit(rows,known,name):
    if rows is None or len(rows)<8:
        return dict(status='unsupported' if rows is None else 'short',n=0 if rows is None else len(rows))
    pattern=masked(rows)
    top,ref=max((similarity(pattern,v),k) for k,v in known.items())
    # Include all prior large streams, including prior near matches.
    known['new/'+name]=pattern
    return dict(status='near' if top>=.80 else 'kept',n=len(rows),score=top,closest=ref)
