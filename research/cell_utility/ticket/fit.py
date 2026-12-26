"""Column-signed ridge compression and matched tanh BP. Single CPU thread."""
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import hashlib
import json
import platform
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .source import need,inputs,get,K,D

WIDTH=48
SCALE=4096.
SEEDS=(41,83,127)
ARMS=("major","linear","random","direct","bp")


def bias(a):
    return np.column_stack((a,np.ones(len(a))))


def stats(a,b):
    return a.T@a,a.T@np.eye(K)[b]


def merge(blocks):
    return tuple(sum(items) for items in zip(*blocks,strict=True))


def ridge(g,y):
    a=g.copy()
    a.flat[::len(a)+1]+=64
    a[-1,-1]-=64
    return np.linalg.solve(a,y)


def shape(g,b):
    b=b.copy()
    b[-1]-=g[-1]@b/g[-1,-1]
    s=((g@b)*b).sum(axis=0)/g[-1,-1]
    return b/np.sqrt(np.maximum(s,1e-10))


def hidden(x,b):
    return bias(np.rint(SCALE*np.tanh(x@b))/SCALE)


def infer(model,x):
    b,w=model
    if b is None:
        return np.argmax(x@w,axis=1)
    return np.argmax(hidden(x,b)@w,axis=1)


def analytic(blocks,mode,seed,first=None):
    if mode=="major":
        w=np.zeros((D,K))
        w[-1]=sum(np.bincount(y,minlength=K) for x,y in blocks)
        return None,w
    g,y=merge(stats(x,t) for x,t in blocks) if first is None else first
    if mode=="linear":
        return None,ridge(g,y)
    rng=np.random.default_rng(seed)
    if mode=="direct":
        b=ridge(g,y)@rng.choice([-1.,1.],size=(K,WIDTH))
    else:
        need(mode=="random")
        b=rng.normal(size=(D,WIDTH))
    b=shape(g,b)
    return b,ridge(*merge(stats(hidden(x,b),t) for x,t in blocks))


def errors(x,y,b,w):
    h=np.tanh(x@b)
    a=bias(h)
    residual=a@w-y
    db=x.T@((residual@w[:-1].T)*(1-h*h))
    return float((residual**2).sum()/(2*len(y))),db/len(y),a.T@residual/len(y)


def bp(blocks,seed):
    x=np.vstack([v for v,y in blocks])
    y=np.eye(K)[np.concatenate([t for _,t in blocks])]
    rng=np.random.default_rng(seed)
    b=rng.normal(0,D**-.5,size=(D,WIDTH))
    w=rng.normal(0,(WIDTH+1)**-.5,size=(WIDTH+1,K))
    params=(b,w)
    m,v=([np.zeros_like(z) for z in params] for j in range(2))
    step=0
    for _ in range(8):
        perm=rng.permutation(len(x))
        for start in range(0,len(perm),512):
            j=perm[start:start+512]
            _,db,dw=errors(x[j],y[j],b,w)
            step+=1
            for z,p,q,grad in zip(params,m,v,(db,dw),strict=True):
                p*=.9
                p+=.1*grad
                q*=.999
                q+=.001*grad*grad
                z-=.003*(p/(1-.9**step))/(np.sqrt(q/(1-.999**step))+1e-8)
    return params


def digest(model):
    h=hashlib.sha256()
    for p in model:
        if p is not None:
            need(np.isfinite(p).all())
            h.update(p.astype("<f8").tobytes())
    return h.hexdigest()


def fit(blocks,arm,seed):
    a,b=perf_counter_ns(),process_time_ns()
    model=bp(blocks,seed) if arm=="bp" else analytic(blocks,arm,seed)
    return model,[perf_counter_ns()-a,process_time_ns()-b]


def jobs(mode):
    if mode==1:
        return [("assistant",16,41,m) for m in ARMS]
    out=[("prefix",count,41,m) for count in [1,2,4,8] for m in ("linear","direct")]
    rng=np.random.default_rng(1600)
    for seed in SEEDS:
        out.extend(("all",16,seed,str(m)) for m in rng.permutation(ARMS))
    return out


def name(row):
    return "_".join(map(str,row))


def pack(out,mode):
    return [(x.astype(np.float64),y) for x,y in (inputs(get(out,i),mode) for i in range(16))]


def removal(blocks):
    # Integer moments, then a NEW hidden pass on the 15 retained shards.
    first=[stats(x,t) for x,t in blocks]
    a=merge(first)
    sub=tuple(x-y for x,y in zip(a,first[0],strict=True))
    keep=blocks[1:]
    clean=merge(first[1:])
    need(all(np.array_equal(x,y) for x,y in zip(sub,clean,strict=True)))
    m=analytic(keep,"direct",41,sub)
    r=analytic(keep,"direct",41)
    need(digest(m)==digest(r))
    return m,r


def save(out):
    dest=Path(out)/"models"
    dest.mkdir(exist_ok=False)
    hashes={}
    elapsed={"numpy":np.__version__,"python":platform.python_version(),"fit_ns":{},"load_ns":{}}
    for mode in [0,1]:
        a,b=perf_counter_ns(),process_time_ns()
        blocks=pack(out,mode)
        elapsed["load_ns"][mode]=[perf_counter_ns()-a,process_time_ns()-b]
        for row in jobs(mode):
            _,count,seed,arm=row
            model,t=fit(blocks[:count],arm,seed)
            key=name(row)
            elapsed["fit_ns"][key]=t
            hashes[key]=digest(model)
            h,w=model
            np.savez(dest/(key+".npz"),b=h if h is not None else np.empty(0),w=w)
            print(key,t,flush=True)
        if mode==0:
            start=perf_counter_ns(),process_time_ns()
            for k,model in zip(("minus","rebuilt"),removal(blocks),strict=True):
                hashes[k]=digest(model)
                np.savez(dest/(k+".npz"),b=model[0],w=model[1])
            elapsed["removal_check_ns"]=[perf_counter_ns()-start[0],process_time_ns()-start[1]]
        del blocks
    for p,value in [("fixed",hashes),("timing",elapsed)]:
        (dest/(p+".json")).write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        save(sys.argv[1])
