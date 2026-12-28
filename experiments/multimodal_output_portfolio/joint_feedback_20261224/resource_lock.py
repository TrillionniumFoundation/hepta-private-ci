"""Vary the optimization rights at each date without composing infeasible allocations."""
import json
import time
from pathlib import Path
import numpy as np
import torch
from resource_opt import C,Problem,require
from resource_study import CAPS,GROUPS,write,digest,profiles,paired
from resource_data import weights,gram,observed,pca
from marginal import assess

ARMS=('base','early','late_preset','late','both','limited','proposal')


def anchor(root,record,cap,k):
    name=f'{cap}_{k}_single'
    path=root/(name+'.npy')
    require(digest(path)==record['models'][name]['file'],'anchor')
    return np.load(path,allow_pickle=False)


def proposal_state(q):
    # Only inner products of publicly available directions. No residuals.
    part=q[:,:,:2,:2]
    return part[:,:,(0,0,1),(0,1,1)].reshape(len(q),12)


def setup(events,folder,base,receipt):
    require(digest(base/'bins.json')==json.loads(receipt.read_bytes())['bins'],'gates')
    bins=json.loads((base/'bins.json').read_bytes())
    data=observed(events,folder,True)
    q=gram(data,data,True)
    view=proposal_state(q)
    a=pca(view)
    return data,bins,dict(coef=a.tolist(),cut=float(np.median(view@a)))


def tasks(data,train,bins,cut,root,record,test):
    person=data[0]
    q=gram(data,train,not test)
    w=weights(person)
    states=profiles(data,bins)
    signal=(proposal_state(q)@cut['coef']>cut['cut']).astype(int)
    # Altering the actual answer changes only the last row and column of the
    # Gram matrix. Require the new gate to ignore those entirely.
    masked=q.copy()
    masked[:,:,:,2]=np.nan
    masked[:,:,2,:]=np.nan
    require(np.array_equal(proposal_state(masked),proposal_state(q)),'input filtration')
    for cap in CAPS:
        for k in (0,2,16):
            early,late=anchor(root,record,cap,k).reshape(2,4)
            for kind in GROUPS:
                first,last=states[kind]
                for role in ARMS:
                    branch=last
                    if role=='proposal':
                        branch=2*first+signal
                    if role=='late_preset':
                        mode='preset'
                    else:
                        mode='feedback'
                    t=Problem(q,w,first,branch,mode,cap,'fixed',k/16.)
                    a=np.tile(early,2)
                    b=np.tile(late,2 if mode=='preset' else 4)
                    ref=np.r_[a,b]
                    if role not in ('early','both'):
                        t.lower[:8]=a
                        t.upper[:8]=a
                    if role in ('base','early'):
                        t.lower[8:]=b
                        t.upper[8:]=b
                    if role in ('limited','proposal'):
                        width=np.tile(.25/C,4)
                        t.lower[8:]=np.maximum(0.,b-width)
                        t.upper[8:]=np.minimum(1.,b+width)
                    require((t.A@ref<=t.B+1e-11).all() and (ref>=t.lower).all() and
                            (ref<=t.upper).all(),'anchor included')
                    yield f'{cap}_{k}_{kind}_{role}',t,ref,role


def fit(events,folder,base,receipt,origin,source,root,manifest):
    torch.set_num_threads(1)
    start=time.perf_counter()
    data,bins,cut=setup(events,folder,base,receipt)
    root.mkdir(mode=0o700)
    write(root/'filter.json',cut)
    old=json.loads(source.read_bytes())
    require(old['source']==digest(receipt),'origin')
    records={}
    for key,p,ref,role in tasks(data,data,bins,cut,origin,old,False):
        base_value=p.assess(ref)[0]
        if role=='base':
            x=ref
            d=dict(value=float(base_value),gap=0.,steps=0,attempts=0)
        else:
            x,d=p.fit()
            if d['value']<base_value:
                d.update(gap=float(d['gap']+d['value']-base_value),value=float(base_value))
                d['gap']=max(0.,d['gap'])
                x=ref
        require((x>=p.lower-1e-13).all() and (x<=p.upper+1e-13).all(),'restriction')
        path=root/(key+'.npy')
        with path.open('xb') as f:
            np.save(f,x,allow_pickle=False)
        records[key]=dict(solver=d,file=digest(path),base=float(base_value),
                          max_shift=float(np.max(abs(x-ref))))
        if role=='proposal':
            print(key,len(records),max(z['solver']['gap'] for z in records.values()),flush=True)
    write(manifest,dict(weights=records,gate=digest(root/'filter.json'),source=digest(source),
                        elapsed=time.perf_counter()-start))


def score(events,folder,base,receipt,origin,source,root,manifest,out):
    torch.set_num_threads(1)
    start=time.perf_counter()
    m=json.loads(manifest.read_bytes())
    require(m['source']==digest(source) and digest(root/'filter.json')==m['gate'],'selection')
    old=json.loads(source.read_bytes())
    require(old['source']==digest(receipt),'baseline')
    train,bins,check=setup(events,folder,base,receipt)
    cut=json.loads((root/'filter.json').read_bytes())
    require(cut==check,'cut')
    models={}
    for key,r in m['weights'].items():
        file=root/(key+'.npy')
        require(digest(file)==r['file'],'policy')
        models[key]=np.load(file,allow_pickle=False)
    data=observed(events,folder,False)
    summaries={}
    contrast={}
    net={}
    for key,p,ref,role in tasks(data,train,bins,cut,origin,old,True):
        x=models[key]
        require((x>=p.lower-1e-13).all() and (x<=p.upper+1e-13).all(),'restriction')
        stats,u=assess(p,x)
        summaries[key]=stats
        net[role]=u
        if role=='proposal':
            g={name:paired(data[0],net[name],net['base']) for name in ARMS[1:]}
            g['adaptation']=paired(data[0],net['late'],net['late_preset'])
            h=g['both']['delta']-g['early']['delta']-g['late']['delta']
            g.update(interaction=h,first=g['early']['delta']+h/2,second=g['late']['delta']+h/2)
            contrast[key[:-len('_proposal')]]=g
    write(out,dict(models=summaries,comparisons=contrast,frozen=digest(manifest),
                   elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    require(sys.argv[1] in ('fit','score'),'mode')
    (score if sys.argv[1]=='score' else fit)(*(Path(x) for x in sys.argv[2:]))
