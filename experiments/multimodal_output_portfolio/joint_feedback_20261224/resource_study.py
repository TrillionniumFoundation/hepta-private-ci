"""Seal policies on 37 events and score the independent 36-event split in another process."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
from resource_data import observed,weights,gram,cuts,split
from resource_opt import C,Problem,RISKS,require,aggregate

CAPS=(8,16,32)
GROUPS=('plain','phase')
TYPES=('single','preset','feedback')


def write(path,value):
    with path.open('x') as f:
        print(json.dumps(value,sort_keys=True,allow_nan=False,indent=2),file=f)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def task_names():
    for cap in CAPS:
        for kind in GROUPS:
            for risk in RISKS:
                for mode in TYPES:
                    yield f'{cap}_{kind}_{risk}_{mode}',(cap,kind,risk,mode)


def profiles(data,partitions):
    _,l,r,_=data
    profiles={}
    for kind,c in partitions.items():
        a,b=split(l,r,kind,c)
        alt,_=split(l,tuple(z[::-1].copy() for z in r),kind,c)
        require(np.array_equal(a,alt),'first-stage adaptation')
        profiles[kind]=a,b
    return profiles


def summarize(task,x):
    require(((task.A@x)<=task.B+1e-10).all() and x.min()>=0,'feasible transfer')
    value,_,_,q,_,u=task.assess(x)
    a,b=np.moveaxis(task.map@x,2,0)
    net=q.sum(-1)/8+q.min(-1)/2-task.price*((a+b)@C)/256
    require(np.max(abs(net-u))<=1e-12 and np.max(a+b)<=1+1e-10,'accounting')
    return dict(price=float(task.w@task.cost@x),components=(task.w@q).tolist(),
          first=(task.w@a).tolist(),second=(task.w@b).tolist(),risk=float(value),
          ce=float(aggregate(u,task.w,1.)[0]),mean=float(task.w@u)),u


def fit(events,folder,root,receipt):
    torch.set_num_threads(1)
    start=time.perf_counter()
    root.mkdir(mode=0o700)
    data=observed(events,folder,True)
    g=gram(data,data,True)
    w=weights(data[0])
    spec={k:cuts(data,k) for k in GROUPS}
    write(root/'bins.json',spec)
    states=profiles(data,spec)
    results={}
    for key,(cap,kind,risk,mode) in task_names():
        p=Problem(g,w,*states[kind],mode,cap,risk)
        x,d=p.fit()
        path=root/(key+'.npy')
        with path.open('xb') as f:
            np.save(f,x,allow_pickle=False)
        s,u=summarize(p,x)
        require(abs(d['value']-s['risk'])<1e-12,'value')
        results[key]=dict(solver=d,training=s,weights=digest(path))
        print(key,'gap',round(d['gap'],12),d['steps'],flush=True)
    write(receipt,dict(n=len(g),participants=len(np.unique(data[0])),
          splits={k:np.bincount(b,minlength=4).tolist() for k,(a,b) in states.items()},
          bins=digest(root/'bins.json'),models=results,elapsed=time.perf_counter()-start))


def paired(person,x,y):
    def compare(mask):
        w=weights(person[mask])
        return float(aggregate(x[mask],w,1.)[0]-aggregate(y[mask],w,1.)[0])
    people=np.unique(person)
    alone=np.array([compare(person==p) for p in people])
    deleted=[compare(person!=p) for p in people]
    return dict(delta=compare(np.ones(len(x),bool)),win=int((alone>1e-12).sum()),
                loss=int((alone< -1e-12).sum()),delete_one=[min(deleted),max(deleted)])


def score(events,folder,root,receipt,out):
    torch.set_num_threads(1)
    start=time.perf_counter()
    manifest=json.loads(receipt.read_bytes())
    require(digest(root/'bins.json')==manifest['bins'],'bins')
    spec=json.loads((root/'bins.json').read_bytes())
    values={}
    for k in manifest['models']:
        p=root/(k+'.npy')
        require(digest(p)==manifest['models'][k]['weights'],'decision')
        values[k]=np.load(p,allow_pickle=False)
    require(set(values)=={k for k,_ in task_names()},'complete')
    train=observed(events,folder,True)
    data=observed(events,folder,False)
    person=data[0]
    g=gram(data,train,False)
    w=weights(person)
    states=profiles(data,spec)
    summaries,util={},{}
    for k,(cap,kind,risk,mode) in task_names():
        task=Problem(g,w,*states[kind],mode,cap,risk)
        summaries[k],util[k]=summarize(task,values[k])
    # No policy, thresholds, or coefficients are changed after scoring.
    results={}
    for cap in CAPS:
        contrasts={}
        for kind in GROUPS:
            def get(mode,risk='fixed'):
                return util[f'{cap}_{kind}_{risk}_{mode}']
            for mode in ('single','preset'):
                contrasts[kind+'_feedback_vs_'+mode]=paired(person,get('feedback'),get(mode))
            for risk in ('neutral','rising'):
                contrasts[kind+'_'+risk+'_vs_fixed']=paired(person,get('feedback',risk),get('feedback'))
        contrasts['phase_vs_plain']=paired(person,util[f'{cap}_phase_fixed_feedback'],
                                                  util[f'{cap}_plain_fixed_feedback'])
        upper=[]
        gaps=[]
        for row in g:
            p=Problem(row[None],np.ones(1),[0],[0],'single',cap,'fixed')
            x,d=p.fit()
            gaps.append(d['gap'])
            upper.append(d['value']+d['gap'])
        oracle=float(aggregate(np.array(upper),w,1.)[0])
        require(max(s['ce'] for k,s in summaries.items() if k.startswith(f'{cap}_'))<=oracle+1e-8,
                'relaxation')
        results[str(cap)]=dict(contrasts=contrasts,oracle=oracle,max_gap=max(gaps))
        print(cap,round(oracle,8),round(time.perf_counter()-start,2),flush=True)
    write(out,dict(n=len(g),participants=len(np.unique(person)),models=summaries,
          splits={k:np.bincount(b,minlength=4).tolist() for k,(a,b) in states.items()},
          frozen=digest(receipt),results=results,elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    mode=sys.argv[1]
    require(mode in ('fit','score'),'command')
    (fit if mode=='fit' else score)(*(Path(x) for x in sys.argv[2:]))
