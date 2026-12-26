"""Two-moment baselines and residual directions on the exposed diagnostic panel."""
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .source import get,D,K,need
from .fit import SEEDS,WIDTH,shape,ridge,merge,digest,stats,pack,errors
from .diagnose import replace_head,replay
from .score import HERE,group,summarize,masks,bounds,model

PAIRS=(WIDTH-K)//2


def whiten(g):
    # x=[z,1], R subtracts the global mean. B satisfies B.T@(G+P)@B=I.
    r=np.eye(D)[:,:-1]
    r[-1]=-g[-1,:-1]/g[-1,-1]
    l=np.linalg.cholesky(r.T@g@r+64*np.eye(D-1))
    return np.linalg.solve(l,r.T).T


def per_class(x,y):
    return np.stack([z.T@z for z in (x[y==i] for i in range(K))])


def moments(x,y,a):
    e=np.eye(K)[y]-x@a
    return np.stack([x.T@(x*v[:,None]) for v in e.T])


def decomposition(h,b):
    # Evaluate both tails of the signed Rayleigh quotient.
    v=b.T@h@b
    values,u=np.linalg.eigh((v+v.T)*.5)
    order=np.argsort(-np.abs(values),kind="stable")[:PAIRS]
    proj=b@u[:,order]
    sign=np.sign(proj[np.abs(proj).argmax(axis=0),np.arange(len(order))])
    need(np.all(sign!=0))
    return values[order],proj*sign


def choose(cov,g):
    b=whiten(g)
    options=[decomposition(h,b) for h in cov]
    def row(i,j):
        return -abs(float(options[i][0][j])),i,j
    picks=[row(i,0) for i in range(K)]
    picks+=sorted(row(i,j) for i in range(K) for j in range(1,PAIRS))[:PAIRS-K]
    return np.column_stack([options[i][1][:,j] for _,i,j in picks])


def quadratic(blocks,kind):
    if kind=="class":
        z=sum(per_class(x,y) for x,y in blocks)
        g=z.sum(axis=0)
        target=z[:,-1,:].T
        cov=z-(target[-1]/g[-1,-1])[:,None,None]*g
        a=ridge(g,target)
        proj=choose(cov,g)
    else:
        g,t=merge(stats(x,y) for x,y in blocks)
        a=ridge(g,t)
        if kind=="residual":
            cov=sum(moments(x,y,a) for x,y in blocks)
            proj=choose(cov,g)
        else:
            need(kind=="random")
            proj=np.random.default_rng(41).normal(size=(D,PAIRS))
    p=shape(g,proj)
    u=np.column_stack((shape(g,a),p,p))
    need(u.shape==(D,WIDTH))
    u[-1,K:K+PAIRS]+=1
    u[-1,K+PAIRS:]-=1
    return replace_head(blocks,u)


def clock():
    return perf_counter_ns(),process_time_ns()


def interval(start):
    return [v-u for u,v in zip(start,clock(),strict=True)]


def series(blocks,seed):
    start=clock()
    x=np.vstack([v for v,y in blocks])
    y=np.eye(K)[np.concatenate([t for _,t in blocks])]
    rng=np.random.default_rng(seed)
    b=rng.normal(0,D**-.5,size=(D,WIDTH))
    w=rng.normal(0,(WIDTH+1)**-.5,size=(WIDTH+1,K))
    params=(b,w)
    m,v=([np.zeros_like(z) for z in params] for j in range(2))
    step=0
    elapsed=[0,0]
    out={}
    for epoch in range(1,9):
        perm=rng.permutation(len(x))
        for start_idx in range(0,len(perm),512):
            j=perm[start_idx:start_idx+512]
            _,db,dw=errors(x[j],y[j],b,w)
            step+=1
            for z,p,q,grad in zip(params,m,v,(db,dw),strict=True):
                p*=.9
                p+=.1*grad
                q*=.999
                q+=.001*grad*grad
                z-=.003*(p/(1-.9**step))/(np.sqrt(q/(1-.999**step))+1e-8)
        if epoch in (1,2,4,8):
            elapsed=[u+v for u,v in zip(elapsed,interval(start),strict=True)]
            out[f"{seed}_bp{epoch}"]=((b.copy(),w.copy()),elapsed)
            start=clock()
    return out


def evaluate(out):
    for split,doc in [("train","train"),("test","holdout")]:
        need(json.loads((out/split/"manifest.json").read_bytes())==
             json.loads((HERE/(doc+".json")).read_bytes()))
    pins=json.loads((HERE/"fixed.json").read_bytes())
    blocks=pack(out,0)
    p={}
    times={}
    order=["residual","class","random","bp"]
    for i,seed in enumerate(SEEDS):
        for kind in order[i:]+order[:i]:
            if kind=="bp":
                for k,(v,cost) in series(blocks,seed).items():
                    p[k]=v
                    times[k]=cost
                need(digest(p[f"{seed}_bp8"])==pins[f"all_16_{seed}_bp"])
            else:
                t=clock()
                v=quadratic(blocks,kind)
                timing=interval(t)
                times[f"{seed}_{kind}"]=timing
                if kind in p:
                    need(digest(v)==digest(p[kind]))
                p[kind]=v
    for kind in ("linear","direct"):
        p[kind]=model(out,f"all_16_41_{kind}",pins)
    samples=[get(out,i) for i in range(16,20)]
    keep=masks(set(k for i in range(16) for k in get(out,i)["keys"]),
               [k for v in samples for k in v["keys"]])
    need(keep.sum()==4700)
    files=np.repeat(np.arange(16,20),[len(v["keys"]) for v in samples])[keep]
    score=json.loads((HERE/"score.json").read_bytes())["models"]
    report={}
    truth={}
    for k,v in p.items():
        vec=[replay(v,s) for s in samples]
        a,b,c=[np.vstack(column)[keep] for column in zip(*vec,strict=True)]
        report[k]=dict(digest=digest(v),true_history=summarize(a),predicted=summarize(c),
                       blank=summarize(b),per_file=[summarize(a[files==i]) for i in range(16,20)])
        truth[k]=a
        if k.endswith("bp8"):
            need(summarize(a)==score["all_16_"+k[:-1]]["primary"])
    for k in ["residual","class","random"]:
        report[k]["contrasts"]={str(seed):bounds(truth[k],truth["linear"],truth[f"{seed}_bp8"])
                                 for seed in SEEDS}
    return report,times


if __name__=="__main__":
    with threadpool_limits(limits=1):
        r,t=evaluate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(t,sort_keys=True,indent=2)+"\n")
    print(json.dumps(r,sort_keys=True,indent=2))
