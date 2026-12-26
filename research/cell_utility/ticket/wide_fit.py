"""Five grouped categorical log-odds projections or full sparse BP."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_limits

from .wide import SIZE,CUTS,load
from .source import K,need
from .fit import SEEDS,WIDTH,errors,hidden,stats,ridge,digest
from .quadratic import clock,interval


def counts(x,y):
    need(x.has_canonical_format and x.shape==(len(y),SIZE))
    z = x[:,:-4].copy()
    z.data.fill(1)
    return z.T @ np.eye(K)[y], np.bincount(y,minlength=K)


def project(c,f,random=None):
    need(c.shape==(SIZE-4,K) and f.shape==(K,) and np.all(f>0))
    b = np.zeros((SIZE,WIDTH))
    prior = f/f.sum()
    rates = np.log1p(c/(20*prior))
    for j,(i,k) in enumerate(zip(CUTS,CUTS[1:])):
        h = .5*(rates[i:k,1:]-rates[i:k,:1])
        if random is not None:
            direction = random.normal(size=h.shape)
            h = direction * np.sqrt((h*h).sum(0)/(direction*direction).sum(0))
        b[i:k,9*j:9*j+9] = h
    b[-4:-1,-3:] = np.eye(3)
    return b


def direct(x,y,divide,mode,seed):
    need(mode in ("all","split","noise"))
    if mode=="split":
        c,f = counts(x[:divide],y[:divide])
        x,y = x[divide:],y[divide:]
    else:
        c,f = counts(x,y)
    rng = np.random.default_rng(seed) if mode=="noise" else None
    b = project(c,f,rng)
    g,r = stats(hidden(x,b),y)
    return b,ridge(g,r)


def descend(x,y,batch,seed):
    start = clock()
    rng = np.random.default_rng(seed)
    b = rng.normal(0,6**-.5,size=(SIZE,WIDTH))
    w = rng.normal(0,(WIDTH+1)**-.5,size=(WIDTH+1,K))
    target = np.eye(K)[y]
    theta = (b,w)
    m,v = ([np.zeros_like(a) for a in theta] for _ in range(2))
    step = 0
    elapsed = [0,0]
    for epoch in range(1,9):
        idx = rng.permutation(len(y))
        for i in range(0,len(idx),batch):
            j = idx[i:i+batch]
            _,db,dw = errors(x[j],target[j],b,w)
            step += 1
            for a,u,q,grad in zip(theta,m,v,(db,dw),strict=True):
                u *= .9
                u += .1*grad
                q *= .999
                q += .001*grad*grad
                a -= .003*(u/(1-.9**step))/(np.sqrt(q/(1-.999**step))+1e-8)
        if epoch in {1,2,4,8}:
            elapsed = [s+t for s,t in zip(elapsed,interval(start),strict=True)]
            yield epoch,theta,elapsed
            start = clock()


def combine(root):
    x,y = [],[]
    for i in range(16):
        a,d = load(root,i)
        x.append(a)
        y.append(d["y"][:,0].astype(np.int64))
    return sparse.vstack(x,format="csr"),np.concatenate(y),sum(a.shape[0] for a in x[:8])


def record(root):
    dst = root/"wide_models"
    dst.mkdir(exist_ok=False)
    start = clock()
    x,y,n = combine(root)
    costs = {"load":interval(start)}
    need(len(y)==190147 and n==95023)
    locks = {}
    def save(key,model,elapsed):
        b,w = model
        need(b.shape==(SIZE,WIDTH) and w.shape==(WIDTH+1,K))
        locks[key] = {"digest":digest(model),"nonzero":[int(np.count_nonzero(a)) for a in model]}
        costs[key] = elapsed
        np.savez(dst/(key+".npz"),b=b,w=w)
        print(key,elapsed,file=sys.stderr,flush=True)
    for seed in SEEDS:
        order = np.random.default_rng([seed,211]).permutation(["all","noise","split","512","2048"])
        for label in order:
            key = f"{seed}_{label}"
            if label.isdigit():
                for e,p,d in descend(x,y,int(label),seed):
                    save(key+"_"+str(e),p,d)
            else:
                start = clock()
                p = direct(x,y,n,label,seed)
                save(key,p,interval(start))
    for k in ("all","split"):
        need(len({locks[f"{i}_{k}"]["digest"] for i in SEEDS})==1)
    return locks,costs


if __name__=="__main__":
    with threadpool_limits(limits=1):
        l,c = record(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(c,sort_keys=True,indent=2)+"\n")
    print(json.dumps(l,sort_keys=True,indent=2))
