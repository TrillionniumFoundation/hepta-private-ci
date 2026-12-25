"""Static experts, probability mixture optimum and features with ridge calibration."""
import itertools
import json
import time
from pathlib import Path
import numpy as np

from test_hits import hits

SOURCES=[[j for j in range(4) if j!=i] for i in range(4)]
CORNERS=np.array(list(itertools.product(range(3),repeat=4)))
TEMPERATURES=(1.,3.,10.,30.,100.)


def norm(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-15)


def scores(ref,x,y):
    mean=ref.mean(0)
    source=norm(x-mean)
    target=norm(y-mean)
    return np.stack([np.stack([source[:,i]@target[:,j].T for i in ids],1)
                     for j,ids in enumerate(SOURCES)],1)


def predict(score,t):
    scaled=score*float(t)
    a=np.exp(scaled-scaled.max(-1,keepdims=True))
    return a/a.sum(-1,keepdims=True)


def summary(p):
    n=len(p)
    q=p[np.arange(n),:,np.arange(n)]
    ok=p.argmax(-1)==np.arange(n)[:,None]
    return dict(ce=float(-np.log(hits(q).mean())),hits=int(ok.sum()),
             all_four=int(ok.all(1).sum()),mean_mass=float(q.mean()),
             masses=q.mean(0).tolist(),top1=ok.sum(0).tolist(),
             hard_ce=float(-np.log(hits(ok).mean())))


def choose(a,ids):
    return a[:,np.arange(4),np.array(ids),:]


def ridge(train,x,keys,k):
    # A separate kernel regression for every masked target. Use only visible sources.
    m=train.mean(0)
    z=norm(train-m)
    u=norm(x-m)
    b=norm(keys-m)
    values=[]
    for j,ids in enumerate(SOURCES):
        t=z[:,ids].reshape(len(z),-1)/np.sqrt(3)
        d=u[:,ids].reshape(len(x),-1)/np.sqrt(3)
        alpha=np.linalg.solve(t@t.T+k*np.eye(len(t)),z[:,j])
        values.append(norm((d@t.T)@alpha)@b[:,j].T)
    return np.stack(values,axis=1)


def controls(train,test):
    # Test gallery order does not affect cosines or probability of the true answer.
    a=scores(train,train,train)
    b=scores(train,test,test)
    out={}
    v=[]
    for t in TEMPERATURES:
        p=predict(a,t)
        for i,index in enumerate(CORNERS):
            v.append((summary(choose(p,index))['ce'],t,i))
    val,t,i=max(v,key=lambda r:r[0])
    opt=CORNERS[i]
    out['probability_corner']=dict(**summary(choose(predict(b,t),opt)),scale=t,
        ids=[SOURCES[j][int(k)] for j,k in enumerate(opt)],train=val,compared=len(v))
    for method in ('signal','probability'):
        def aggregate(s,t):
            return predict(s.mean(2),t) if method=='signal' else predict(s,t).mean(2)
        t=max(TEMPERATURES,key=lambda t:summary(aggregate(a,t))['ce'])
        out[method]=dict(**summary(aggregate(b,t)),scale=t)
    # Only use the query exclusion for fitting the ridge map. The gallery is unlabeled.
    options=[]
    for r in (.01,.1,1.,10.):
        z=np.stack([ridge(np.delete(train,i,axis=0),train[i:i+1],train,r)[0] for i in range(8)])
        for t in TEMPERATURES:
            options.append((summary(predict(z,t))['ce'],r,t))
    val,r,t=max(options,key=lambda v:v[0])
    scores_r=ridge(train,test,test,r)
    out['ridge']=dict(**summary(predict(scores_r,t)),shrinkage=r,scale=t,loo=val)
    out["centering_check"]=summary(predict(b.mean(2),10.))
    return out


def run(cache,result):
    import torch
    torch.set_num_threads(1)
    from retrieval import read_data
    _,_,ref=read_data(cache)
    x=ref.double().numpy()
    record=controls(x[8:],x[:8])
    with result.open('x') as f:
        print(json.dumps(record,indent=2,sort_keys=True,allow_nan=False),file=f)


if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]),Path(sys.argv[2]))
