"""Response to independent changes in marginal cost and the hard resource ceiling."""
import json
from pathlib import Path
import time
import numpy as np
import torch
from resource_opt import C,Problem,require,aggregate
from resource_data import observed,weights,gram,split
from resource_study import CAPS,TYPES,digest,write,summarize,paired

MULT=(0,1,2,4,8,16)  # sixteenths of the declared marginal fee


def names():
    for cap in CAPS:
        for k in MULT:
            for mode in TYPES:
                yield f'{cap}_{k}_{mode}',(cap,k,mode)


def setup(events,folder,base,receipt,test):
    torch.set_num_threads(1)
    require(digest(base/'bins.json')==json.loads(receipt.read_bytes())['bins'],'bins')
    c=json.loads((base/'bins.json').read_bytes())['phase']
    train=observed(events,folder,True)
    f,z=split(train[1],train[2],'phase',c)
    wt=weights(train[0])
    mass=np.bincount(z,weights=wt,minlength=4).reshape(2,2)
    conditional=mass/mass.sum(1,keepdims=True)
    require((conditional>0).all(),'support')
    data=observed(events,folder,False) if test else train
    first,last=split(data[1],data[2],'phase',c)
    return data[0],gram(data,train,not test),first,last,conditional


def assess(task,x):
    record,u=summarize(task,x)
    amount=task.cost@x
    mean_spend=task.w@amount
    record.update(saturated=float(task.w@(abs(amount-task.cap)<1e-6)),
                  amount_max=float(amount.max()),gross=float(task.w@u+task.price*mean_spend/256),
                  active=[float(task.w@z) for z in ((task.map@x).sum(2)>1e-6).T])
    return record,u


def ablate(task,x,cond):
    # Same first-stage commitments. At the second date, hide the branch index
    # but keep both legal proposals. Compare a coin and its deterministic mean.
    table=x[8:].reshape(2,2,4)
    folded=(table*cond[:,:,None]).sum(1)
    def predict(t):
        z=np.r_[x[:8],t.flatten()]
        require(np.all(task.A@z<=task.B+1e-11),'conditional feasibility')
        return task.assess(z)[-1]
    pooled=predict(np.repeat(folded,2,axis=0))
    coin=np.column_stack([predict(np.repeat(table[:,k],2,axis=0)) for k in range(2)])
    mixed=-np.log(np.sum(np.exp(-coin)*cond[task.first],axis=1))
    require(np.min(pooled-mixed)>-1e-11,'concavity')
    return pooled,mixed,float(abs(table[:,0]-table[:,1]).max())


def fit(events,folder,base,receipt,root,manifest):
    start=time.perf_counter()
    person,q,a,b,cond=setup(events,folder,base,receipt,False)
    w=weights(person)
    root.mkdir(mode=0o700)
    record={}
    for name,(cap,k,mode) in names():
        task=Problem(q,w,a,b,mode,cap,'fixed',k/16.)
        x,d=task.fit()
        file=root/(name+'.npy')
        with file.open('xb') as f:
            np.save(f,x,allow_pickle=False)
        r,u=assess(task,x)
        record[name]=dict(training=r,solver=d,file=digest(file))
        if mode=='feedback':
            pooled,mixed,shift=ablate(task,x,cond)
            record[name].update(average=paired(person,u,pooled),coin=paired(person,u,mixed),
                               maximum_response=shift)
            print(cap,k,d['value'],d['gap'],flush=True)
    write(manifest,dict(source=digest(receipt),models=record,elapsed=time.perf_counter()-start))


def score(events,folder,base,receipt,root,manifest,out):
    start=time.perf_counter()
    lock=json.loads(manifest.read_bytes())
    require(lock['source']==digest(receipt),'frozen')
    arrays={}
    for name,_ in names():
        f=root/(name+'.npy')
        require(digest(f)==lock['models'][name]['file'],'weights')
        arrays[name]=np.load(f,allow_pickle=False)
    person,q,a,b,cond=setup(events,folder,base,receipt,True)
    w=weights(person)
    models={}
    comparisons={}
    net={}
    for name,(cap,k,mode) in names():
        task=Problem(q,w,a,b,mode,cap,'fixed',k/16.)
        models[name],net[name]=assess(task,arrays[name])
        if mode=='feedback':
            pooled,mixed,shift=ablate(task,arrays[name],cond)
            y=net[name]
            data={j:paired(person,y,net[f'{cap}_{k}_{j}']) for j in ('single','preset')}
            data.update(average=paired(person,y,pooled),coin=paired(person,y,mixed),
                average_ce=float(aggregate(pooled,w,1.)[0]),coin_ce=float(aggregate(mixed,w,1.)[0]),
                maximum_response=shift)
            comparisons[f'{cap}_{k}']=data
    write(out,dict(frozen=digest(manifest),models=models,comparisons=comparisons,
          elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    require(sys.argv[1] in ('fit','score'),'mode')
    (score if sys.argv[1]=='score' else fit)(*(Path(x) for x in sys.argv[2:]))
