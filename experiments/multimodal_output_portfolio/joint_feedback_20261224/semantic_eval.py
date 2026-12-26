"""Freeze action tables on training data, then score on a later arrival of held-out counts."""
import hashlib
import json
import math
import os
from pathlib import Path
import time

import numpy as np
from window_control import (GROUP,BITS,GAIN,require,execute,schedule,marginal)
STATES=np.arange(256)
MODES='feedback','preset','immediate','neutral','separate'


def baselines(n,t):
    # t[x,s,y] is the subject-balanced training mass, not raw example counts.
    x=STATES
    counts=t*n
    g=counts.sum(0)+1/256
    base=np.broadcast_to(g/g.sum(),counts.shape)
    parent=base
    for size in (4,16,256):
        low=counts.reshape(-1,size,16,16).sum(0)
        z=low+128*parent[:size]
        parent=(z/z.sum((1,2),keepdims=True))[x%size]
    q=np.ones_like(t)
    for j in range(4):
        hist=(x>>j)&1
        cell=2*BITS[:,None,j]+BITS[None,:,j]
        joint=np.stack([counts[hist==b].sum(0) for b in (0,1)])
        mass=np.stack([joint[:,cell==c].sum(1) for c in range(4)],-1)+.5
        q*=(mass/mass.sum(1,keepdims=True))[hist][:,cell]
    return dict(global_frequency=base,factor=q,hierarchy=parent)


def collapse(plan):
    # A complete frozen table. Each row is evaluated by an adapted paid reader.
    z=np.empty((256,16,3),dtype=np.int64)
    for x in range(256):
        for s in range(16):
            z[x,s]=execute(plan,x,lambda j:int(BITS[s,j]))
    return z


def tables(p):
    return {m:collapse(schedule(marginal(p) if m=='separate' else p,
                           'feedback' if m=='separate' else m)) for m in MODES}


def fixed():
    return {k:np.broadcast_to(np.stack([d,0*d+33,0*d],1)[:,None,:],(256,16,3))
            for k,d in [('all_change',STATES*0),('all_same',STATES*0+15),('recent',STATES%16)]}


def measured(a,t):
    # participant-level exponential losses; all reported CE use their pooled mean.
    answer,cost,mask=np.moveaxis(a,2,0)
    gain=GAIN[answer]
    fee=cost[:,:,None]/256.
    moment=(t*np.exp(fee-gain)).sum((1,2,3))
    mean=t.mean(0)
    hit=(BITS[answer][:,:,None,:]==BITS[None,None,:,:])
    acc=(mean[:,:,:,None]*hit).sum((0,1,2))
    prob=mean.sum(-1)
    reads=(prob[:,:,None]*BITS[mask]).sum((0,1))
    count=BITS[mask].sum(-1)
    require(count.max()<=2 and abs(prob.sum()-1)<1e-12,"feasible")
    return dict(ce=-math.log(moment.mean()),fee=float((mean*fee).sum()),
                gross=float((gain*mean).sum()),accuracy=acc.tolist(),
                all_four=float((mean*hit.all(-1)).sum()),reads=reads.tolist(),
                purchase_count=[float(prob[count==k].sum()) for k in (0,1,2)]),moment


def diff(x,y):
    drop=np.log((y.sum()-y)/(x.sum()-x))
    return dict(ce=math.log(y.mean()/x.mean()),win=int((x<y-1e-12).sum()),
                tie=int((abs(x-y)<=1e-12).sum()),loss=int((x>y+1e-12).sum()),
                delete_one=[float(drop.min()),float(drop.max())])


def digits(k):
    return hashlib.sha256(np.ascontiguousarray(k,dtype='<i8').tobytes()).hexdigest()


def prepare(train,fit,manifest,folder,public):
    import torch
    from semantic_fit import panel,coordinates,KINDS,SEEDS,ARMS,get,seal
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    os.umask(0o077)
    start=time.perf_counter()
    folder.mkdir(mode=0o700)
    n,t=panel(train,'train')
    laws=baselines(n,t.mean(0))
    record=json.loads(manifest.read_bytes())
    with torch.no_grad():
        for s in SEEDS:
            for k in KINDS:
                name=f'{k}_{s}'
                for arm in ARMS:
                    path=fit/(name+'_'+arm+'.pt')
                    require(seal(path)==record['results'][name][arm]['sha256'],"checkpoint")
                    net,mu,sd=get(path,k)
                    q=net(coordinates(mu,sd)).double().softmax(-1)
                    laws[name+'_'+arm]=q.reshape(-1,16,16).numpy()
    bindings={}
    for name,p in laws.items():
        plans=tables(p)
        dest=folder/(name+'.npz')
        with dest.open('xb') as f:
            np.savez_compressed(f,p=p,**plans)
        bindings[name]=dict(file=seal(dest),policies={k:digits(a) for k,a in plans.items()})
    saved=dict(training_sha256=seal(manifest),policies=bindings,constants={
              k:digits(v) for k,v in fixed().items()},elapsed=time.perf_counter()-start)
    with public.open('x') as f:
        print(json.dumps(saved,sort_keys=True,indent=2),file=f)
    print('frozen',len(bindings),len(MODES),flush=True)


def evaluate(test,folder,public,report):
    import torch
    from semantic_fit import panel,integrate,plan,KINDS,SEEDS,ARMS,seal
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    start=time.perf_counter()
    j=json.loads(public.read_bytes())
    n,t=panel(test,'eval')
    z=t.mean(0)
    hold=torch.tensor(z)
    results={}
    raw={}
    for name,binding in j['policies'].items():
        src=folder/(name+'.npz')
        require(seal(src)==binding['file'],"plan")
        with np.load(src,allow_pickle=False) as d:
            p=d['p']
            modes={m:d[m] for m in MODES}
        ce=-math.log(integrate(plan(torch.tensor(p)),hold).sum().item())
        item=dict(nll=float(-(z*np.log(p)).sum()),soft=ce)
        for m,plan_data in modes.items():
            require(digits(plan_data)==binding['policies'][m],"plan identity")
            item[m],raw[name,m]=measured(plan_data,t)
        item['feedback_minus']={k:diff(raw[name,'feedback'],raw[name,k]) for k in MODES[1:]}
        results[name]=item
    constants={}
    for name,a in fixed().items():
        require(digits(a)==j['constants'][name],"fixed")
        constants[name],raw[name,'fixed']=measured(a,t)
    differences={}
    means={}
    for k in KINDS:
        for s in SEEDS:
            key=f'{k}_{s}'
            u=key+'_utility'
            differences[key]={}
            for a in ARMS[:2]:
                m=key+'_'+a
                d=diff(raw[u,'feedback'],raw[m,'feedback'])
                differences[key][a]=dict(**d,**{t0:results[u][t0]-results[m][t0] for t0 in ('soft','nll')})
        means[k]={}
        for a in ARMS:
            members=[results[f'{k}_{s}_{a}'] for s in SEEDS]
            means[k][a]={**{m:float(np.mean([r[m]['ce'] for r in members])) for m in MODES},
                           **{m:float(np.mean([r[m] for r in members])) for m in ('soft','nll')}}
    def dm(k):
        return means[k]['utility']['feedback']-means[k]['likelihood']['feedback']
    score=dict(n=n,participants=len(t),policy_sha256=seal(public),results=results,
           constants=constants,differences=differences,means=means,interaction=dm('phase')-dm('plain'),
           seconds=time.perf_counter()-start)
    with report.open('x') as f:
        print(json.dumps(score,sort_keys=True,allow_nan=False,indent=2),file=f)
    print('evaluated',n,flush=True)


if __name__=='__main__':
    import sys
    fn={'prepare':prepare,'evaluate':evaluate}[sys.argv[1]]
    fn(*(Path(x) for x in sys.argv[2:]))
