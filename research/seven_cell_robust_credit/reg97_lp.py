"""Test whether a frozen feature map admits any strictly separated Q12 classes."""
from pathlib import Path
import sys,json
import numpy as np
import scipy
from scipy.optimize import linprog
from reg93_memory import rows,restore,finish
from reg93_edit import design
from reg95_core import setup,train,inspect
from reg94_gate import Q,load
from lineage_source import check,digest,wire
from time import process_time_ns as now


def matrices(width,seed):
    sample=rows(seed)
    group=sorted(sample[:24])+sorted(sample[24:])
    parent=restore(train(group[:24],seed,width))
    c=setup(group,seed,parent)
    h=design(c,group)
    labels=np.array([c.catalog.index(y) for x,y,s in group])
    u=np.rint(Q*h).astype(np.int64)
    count=len(c.catalog)
    base=np.eye(count,dtype=np.int64)
    contrasts=np.array([base[y]-base[j] for y in labels for j in range(count) if j!=y])
    a=(np.repeat(u,count-1,axis=0)[:,:,None]*contrasts[:,None,:]).reshape(len(contrasts),-1)
    return group,parent,c,h,u,labels,a


def separate(a):
    n,m=a.shape
    # Under |weight| <= 1, maximize the common margin, taking the Q12 features as given.
    lp=linprog(np.r_[np.zeros(m),-1],A_ub=np.c_[-a/Q,np.ones(n)],b_ub=np.zeros(n),
               bounds=[(-1,1)]*m+[(0,None)],method="highs-ds")
    check(lp.success and np.isfinite(lp.x).all())
    v=lp.x[:-1]
    gap=float(np.min(a@v/Q))
    check(abs(gap+lp.fun)<1.e-6 and np.max(abs(v))<=1.0000001)
    return v,gap


def one(fn,width,seed):
    group,parent,c,h,u,labels,a=matrices(width,seed)
    x,gap=separate(a)
    meta=dict(seed=seed,features=digest([u.tolist(),labels.tolist()]),gap=round(gap*10**10))
    if gap<=1.e-8:
        return dict(**meta,status="zero")
    clock=now()
    start=c.parameters_digest()
    # Worst-case allowance for each pair using only feature dimension and the common scale.
    d=h.shape[1]
    residual=gap-d/Q-2*d*2.**-23
    if residual<=0:
        return dict(**meta,status="unresolved")
    scale=(4+2*d/Q+2*d/(Q*Q))/residual
    if scale>=32767.:
        return dict(**meta,status="unresolved")
    weights=scale*x.reshape(d,len(c.catalog))
    c.B,c.b=weights[:-1],weights[-1]
    c=finish(c,group,seed,parent,start,"q12-feasibility",1,len(group),clock)
    test=inspect(c,group,fn)
    val=h@np.vstack((c.B,c.b))
    actual=val[np.arange(len(group)),labels]
    val[np.arange(len(group)),labels]=-np.inf
    smallest=float(np.min(actual-np.max(val,axis=1)))
    check(test["passed"] and smallest>3.)
    return dict(**meta,status="certified",scale=round(scale*10**6),margin=round(smallest*10**6),
                peak=test["gate"]["peak"],parameters=c.parameters_digest())


def run(fn):
    results={}
    for width in (8,16):
        data=json.loads(Path(f"reg95_{width}.json").read_bytes())
        seeds=[r[0] for r in data if not r[7]]
        check(len(seeds)==(123 if width==8 else 10))
        results[width]=[one(fn,width,s) for s in seeds]
    return dict(scipy=scipy.__version__,rows=results)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(load(Path(sys.argv[1]),[]))))
