"""Actor-disjoint natural short-video and audiovisual pairing diagnostics."""
import argparse
import json
from pathlib import Path
from time import perf_counter,thread_time
from hashlib import sha256

import numpy as np
from scipy.special import softmax

import flow,baselines,experiment
from hia_debt.model import DC0,DP0,reference_kernel
from .prepare import ROOT,array_hash

CFG=json.loads((ROOT/'protocol.json').read_text())
DEBT=reference_kernel()


def tangent(x):
    return flow.C0+DC0*(x-flow.D),flow.P0+DP0*(x-flow.D),DC0,DP0


def parts(fold):
    ids=(np.arange(24)+4*fold)%24+1
    return ids[:16],ids[16:20],ids[20:]


def inputs(path):
    with np.load(path,allow_pickle=False) as f:
        if array_hash(f)!=json.loads((ROOT/'source.json').read_text())['arrays_sha256']:
            raise ValueError('source hash')
        labels=np.asarray([list(map(int,v.split('-'))) for v in f['ids']])
        video=f['visual']/652800.
        audio=f['audio']/(70*1024.)
    # Remove per-clip static background, leaving only temporal appearance changes.
    video-=video.mean(axis=1,keepdims=True)
    assert np.array_equal(labels[::2,[0,1,2,3,5]],labels[1::2,[0,1,2,3,5]])
    assert np.all(labels[::2,4]==1) and np.all(labels[1::2,4]==2)
    return video,audio,labels


def examples(data,task):
    v,a,labels=data
    actors=labels[:,-1]
    if task=='video':
        return {'main':v,'reverse':v[:,::-1]},labels[:,3]-1,actors
    n=len(v)
    visual=v[:,1:3]
    other=np.arange(n)^1
    if task=='order':
        def combine(aud):
            return np.stack([np.concatenate([visual[:,::i],aud[:,::j]],axis=-1)
                             for i in (1,-1) for j in (1,-1)],axis=1).reshape(n*4,2,-1)
        tensors={'main':combine(a[:,0]),'minus':combine(a[:,1]),'plus':combine(a[:,2]),
                 'other':combine(a[other,0])}
        y=np.tile([1,0,0,1],n)
        groups=np.repeat(actors,4)
    elif task=='take':
        matched=np.concatenate([visual,a[:,0]],axis=2)
        crossed=np.concatenate([visual,a[other,0]],axis=2)
        tensors={'main':np.stack([matched,crossed],axis=1).reshape(n*2,2,-1)}
        y=np.tile([1,0],n)
        groups=np.repeat(actors,2)
    else:
        raise ValueError(task)
    # Each modality's exact examples occur with both labels even within person.
    x=tensors['main']
    for k in np.unique(groups):
        for z in (x[:,:,:64],x[:,:,64:]):
            halves=[sorted(r.tobytes() for r in z[(groups==k)&(y==label)]) for label in (0,1)]
            if halves[0]!=halves[1]:
                raise ValueError('unimodal imbalance')
    return tensors,y,groups


def fold_data(data,task,fold):
    arrays,y,actors=data
    train,dev,test=[np.isin(actors,ids) for ids in parts(fold)]
    assert np.all(train.astype(int)+dev+test==1)
    x=arrays['main']
    mu,sd=x[train].mean((0,1)),x[train].std((0,1))+1e-6
    scaled={k:(a-mu)/sd for k,a in arrays.items()}
    tests={k:a[test] for k,a in scaled.items()}
    if task!='video':
        tests['silent']=tests['main'].copy()
        tests['silent'][:,:,64:]=0
        tests['blank']=tests['main'].copy()
        tests['blank'][:,:,:64]=0
    return scaled['main'][train],y[train],scaled['main'][dev],y[dev],tests,y[test],actors[test]


def network(kind,d,seed):
    if kind in ('attention','lif'):
        key='transformer' if kind=='attention' else kind
        p=baselines.init(key,d,CFG['hidden'],2,np.random.default_rng(seed))
        return p,lambda p,x,dy=None:baselines.run(key,p,x,dy)
    key='leak' if kind=='leak' else 'hx'
    p=flow.init(key,d,CFG['hidden'],2,np.random.default_rng(seed))
    kernel=tangent if kind=='tangent' else DEBT
    return p,lambda p,x,dy=None:flow.run(key,p,x,dy,kernel=kernel)


def trained(kind,seed,x,y,v,t):
    p,run=network(kind,x.shape[-1],seed)
    rng=np.random.default_rng(1000+seed)
    m,u=[{k:np.zeros_like(a) for k,a in p.items()} for _ in range(2)]
    best=float('inf')
    step=0
    for epoch in range(1,CFG['epochs']+1):
        ids=rng.permutation(len(y))
        for i in range(0,len(ids),CFG['batch']):
            take=ids[i:i+CFG['batch']]
            xx=x[take]
            dy=softmax(run(p,xx)[0],axis=1)
            dy[np.arange(len(take)),y[take]]-=1
            g=run(p,xx,dy/len(take))[2]
            step+=1
            experiment.adam(p,g,m,u,step,lr=CFG['learning_rate'])
        score=experiment.ce(run(p,v)[0],t)
        if score<best:
            best,selected,choice=score,{k:a.copy() for k,a in p.items()},epoch
    return lambda a:run(selected,a)[0],choice,sum(a.size for a in selected.values())


def direct(kind,seed,x,y,v,t):
    if kind=='frozen_debt':
        p,run=network('debt',x.shape[-1],seed)
        def fe(a):
            return run(p,a)[1]
    elif kind=='bilinear':
        def fe(a):
            return np.einsum('ntj,ntk->njk',a[:,:,:64],a[:,:,64:]).reshape(len(a),-1)
    elif kind=='linear':
        def fe(a):
            return a.reshape(len(a),-1)
    else:
        raise ValueError(kind)
    f=fe(x)
    mu=f.mean(axis=0)
    f=f-mu
    val=fe(v)-mu
    k=f@f.T
    scale=max(1e-12,np.trace(k)/len(k))
    target=2.*y-1
    def logits(q):
        return np.column_stack((-q,q))
    # Exact crossover balance implies f.T @ target = 0 for additive linear
    # features. Suppress numerical sign flips of a mathematically exact tie.
    if kind=='linear' and x.shape[1:]==(2,88):
        assert np.max(abs(f.T@target))<1e-8
        return lambda a:np.zeros((len(a),2)),CFG['ridge'][0],f.shape[1]
    best=float('inf')
    for lam in CFG['ridge']:
        # Fit a single signed response since the binary targets sum to zero.
        w=f.T@np.linalg.solve(k+lam*scale*np.eye(len(f)),target)
        metric=experiment.ce(logits(val@w),t)
        if metric<best:
            best,selected,choice=metric,w,lam
    return lambda a:logits((fe(a)-mu)@selected),choice,selected.size


def evaluate(kind,seed,parts):
    x,y,v,yd,tests,yt,groups=parts
    fit=trained if kind in CFG['bp_models'] else direct
    start,clock=perf_counter(),thread_time()
    predict,choice,size=fit(kind,seed,x,y,v,yd)
    z=predict(tests['main'])
    wall,cpu=perf_counter()-start,thread_time()-clock
    score={}
    for key,test in tests.items():
        logits=z if key=='main' else predict(test)
        right=logits.argmax(1)==yt
        score[key]=[int(right[groups==g].sum()) for g in sorted(set(groups))]
        if key in ('silent','blank'):
            assert all(2*r==int((groups==g).sum()) for r,g in zip(score[key],sorted(set(groups))))
    return dict(choice=choice,size=size,cpu=cpu,wall=wall,counts=score,
                ce=experiment.ce(z,yt),hash=sha256(z.argmax(1).astype('u1').tobytes()).hexdigest())


def run_task(data,task):
    ex=examples(data,task)
    out=[]
    for fold in range(6):
        partition=fold_data(ex,task,fold)
        actors=partition[-1]
        ids=sorted(map(int,set(actors)))
        section=dict(fold=fold,actors=ids,n=[int(np.sum(actors==i)) for i in ids],models={})
        kinds=CFG['bp_models']+CFG['direct_models'][:2 if task=='video' else 3]
        for i,seed in enumerate(CFG['seeds']):
            roll=(fold+i)%len(kinds)
            for kind in kinds[roll:]+kinds[:roll]:
                if kind in ('linear','bilinear') and i:
                    continue
                section['models'].setdefault(kind,[]).append(evaluate(kind,seed,partition))
        out.append(section)
        print(task,fold,ids,flush=True)
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('features',type=Path)
    parser.add_argument('--task',required=True,choices=CFG['tasks'])
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    results=run_task(inputs(args.features),args.task)
    args.output.write_text(json.dumps(results,separators=(',',':'),allow_nan=False)+'\n')
