"""Simultaneous five-component frontiers at three accounting assumptions."""
import json
import time
import numpy as np
from balance_opt import Balance,C,CREDITS,require
from guard_study import digest,write,reference,paired,extract,weights

VIEWS=('phase','plain','joined','phase_direct','shock4','single')
MAIN='phase_open_0'


def cases():
    for k in VIEWS:
        for lock in ('fixed','open'):
            for i,s in enumerate(CREDITS):
                yield f'{k}_{lock}_{i}',(k,lock,s)


def build(q,w,d,ref,k,lock,s):
    mode={'single':'single','shock4':'blind'}.get(k,'paired')
    group=d[k if k!='single' else 'phase']
    return Balance(q,w,group,ref,mode,lock,s)


def record(p,t,x):
    require(t.feasible(x),'allocation')
    v,_,_,q,_,u=t.assess(x)
    a,b=np.moveaxis(t.map@x,2,0)
    raw=1+(a+b)@C
    credit=8*t.s*np.minimum(b[:,1],b[:,3])
    used=raw-credit
    require(abs(used-(1+t.cost@x)).max()<1.e-10 and used.max()<=16+1.e-10,'debits')
    gross=q.sum(1)/8+q.min(1)/2
    exact=gross-(1+(used-1)/16)/256
    require(abs(exact-u).max()<1.e-11,'net')
    out=t.vector(x)
    ratio=t.gains(x)
    prior=t.assess(t.anchor)[-1]
    return dict(reference=t.ref.tolist(),quality=(t.w@q).tolist(),ce=float(v),
                absolute=(out-t.ref).tolist(),relative=ratio.tolist(),
                minimum=float(ratio.min()),strict=bool(np.min(ratio)>1.e-8),
                mean_use=float(t.w@used),peak=float(used.max()),undiscounted=float(t.w@raw),
                would_exceed=int((raw>16+1.e-10).sum()),credit=float(t.w@credit),
                first=(t.w@a).tolist(),second=(t.w@b).tolist(),change=paired(p,u,prior)),u


def contrasts(p,table,net):
    result={}
    for name,(_,lock,s) in cases():
        a=table[name]
        key=f'single_{lock}_{CREDITS.index(s)}'
        b=table[key]
        diff=np.array(a['quality'])-np.array(b['quality'])
        result[name]=dict(paired=paired(p,net[name],net[key]),components=diff.tolist(),
                          min_change=a['minimum']-b['minimum'])
    return result


def train(prepared,receipt,root,old,dest,report):
    start=time.perf_counter()
    meta=json.loads(receipt.read_bytes())
    require(digest(prepared/'training.npz')==meta['training'],'inputs')
    ref=reference(root,old)
    dest.mkdir(mode=0o700)
    table,files,net={},{},{}
    with np.load(prepared/'training.npz',allow_pickle=False) as d:
        p,w,q=d['person'],d['w'],d['q']
        require(len(p)==29 and np.array_equal(w,weights(p)),'training')
        for name,c in cases():
            task=build(q,w,d,ref,*c)
            x,r=task.fit()
            row,net[name]=record(p,task,x)
            require(abs(r['value']-row['minimum'])<1.e-12,'bound')
            path=dest/(name+'.npy')
            with path.open('xb') as f:
                np.save(f,x,allow_pickle=False)
            table[name]=dict(**row,solver=r)
            files[name]=digest(path)
            print(name,r,flush=True)
    write(report,dict(primary=MAIN,source=digest(receipt),anchor=digest(old),files=files,
                      models=table,vs_single=contrasts(p,table,net),elapsed=time.perf_counter()-start))


def score(args,src,prepared,source,prior,gates,receipt,root,old,models,freeze,report,cache):
    import torch
    torch.set_num_threads(1)
    start=time.perf_counter()
    data=json.loads(freeze.read_bytes())
    meta=json.loads(receipt.read_bytes())
    require(digest(receipt)==data['source'] and digest(old)==data['anchor'] and
            digest(gates/'extra.json')==meta['splits'] and digest(source)==meta['source'] and
            digest(prior)==meta['prior'] and data['primary']==MAIN,'binding')
    ref=reference(root,old)
    values={}
    require(set(data['files'])==dict(cases()).keys(),'coverage')
    for name,_ in cases():
        path=models/(name+'.npy')
        require(digest(path)==data['files'][name],'rule')
        values[name]=np.load(path,allow_pickle=False)
    p,w,q,groups=extract(*args,src,prepared,source,prior,False,gates)
    require(len(p)==28 and len(np.unique(p))==7,'evaluation')
    with cache.open('xb') as stream:
        np.savez(stream,person=p,w=w,q=q,**groups)
    table,net={},{}
    for name,c in cases():
        t=build(q,w,groups,ref,*c)
        table[name],net[name]=record(p,t,values[name])
    write(report,dict(freeze=digest(freeze),cache=digest(cache),primary=MAIN,models=table,
                      vs_single=contrasts(p,table,net),elapsed=time.perf_counter()-start))
