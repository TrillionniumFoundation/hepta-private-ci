"""Block projections for a fixed feature map. Keep the dual corrections for prior rows."""
from copy import deepcopy
from time import process_time_ns as now
import numpy as np
from reg93_memory import Cell,canonical,key_digest,finish,restore
from reg93_edit import project,design,MARGIN
from lineage_source import check

WIDTHS=(8,16,24,32,48)
SEEDS=range(20131,20259)
STOP=3.
BUDGET=64


def train(group,seed,width,parent=None):
    x,y,e=zip(*sorted(group),strict=True)
    return Cell.fit(x,y,seed,hidden=width,parent=parent,support_ids=[[s] for s in e])


def setup(group,seed,parent):
    check(parent.kind=="semantic" and parent.threshold==.5 and parent.acceptance_enabled)
    check(parent.calibration is None and parent.dimension==64 and parent.hidden in WIDTHS)
    check(len(group) in (32,40) and len({x for x,v,s in group})==len({s for x,v,s in group})==len(group))
    check(parent.supports=={key_digest(x):[s] for x,v,s in group[:24]})
    check(parent.lineage_sources==sorted(s for x,v,s in group[:24]))
    c=deepcopy(parent)
    c.catalog=sorted([dict(factor=k,label=f"group-{k}") for k in {v["factor"] for x,v,s in group}],
                     key=canonical)
    check(2<=len(c.catalog)<=8)
    c.supports={key_digest(x):[s] for x,v,s in group}
    c.lineage_sources=sorted(s for x,v,s in group)
    rng=np.random.default_rng(seed)
    rng.normal(size=(64,c.hidden))
    c.B=rng.normal(0,.03,(c.hidden,len(c.catalog)))
    c.b=np.zeros(len(c.catalog))
    for j,v in enumerate(parent.catalog):
        k=c.catalog.index(v)
        c.B[:,k]=parent.B[:,j]
        c.b[k]=parent.b[j]
    return c


def gaps(scores,y):
    rival=scores.copy()
    idx=(np.arange(len(y)),y)
    rival[idx]=-np.inf
    return scores[idx]-rival.max(axis=1)


def evaluate_dual(h,w,blocks,y,delta):
    rows=np.arange(len(y))
    lam=np.maximum(-blocks,0.)
    lam[rows,y]=0
    direction=-lam
    direction[rows,y]=lam.sum(axis=1)
    update=h.T@direction
    base=h@w
    need=MARGIN+base-base[rows,y,None]
    lower=float((need*lam).sum()-.5*np.sum(update**2))
    err=float(np.max(abs(delta-update)))
    check(err<1.e-7)
    return max(0.,lower),err


def optimize(h,w,y):
    blocks=np.zeros((len(y),w.shape[1]))
    z=w.copy()
    norm2=np.sum(h**2,axis=1)
    history=[]
    for turn in range(1,BUDGET+1):
        for j,r in enumerate(h):
            free=z-np.outer(r,blocks[j])
            score=r@free
            u=(project(score,y[j])-score)/norm2[j]
            z=free+np.outer(r,u)
            blocks[j]=u
        gap=float(gaps(h@z,y).min())
        lower,err=evaluate_dual(h,w,blocks,y,z-w)
        check(not history or lower>=history[-1][0]-1.e-7)
        history.append((lower,gap))
        if gap>=STOP:
            break
    # Scaling the entire output gives a feasible comparator when the minimum gap is positive.
    upper=None
    if gap>0:
        factor=max(1.,MARGIN/gap)
        upper=float(.5*np.sum((factor*z-w)**2))
        check(lower<=upper+1.e-7 and np.isfinite(upper))
    return z,dict(turns=turn,gap=gap,delta=float(np.linalg.norm(z-w)),dual=lower,upper=upper,err=err)


def adapt(group,seed,parent):
    clock=now()
    c=setup(group,seed,parent)
    init=c.parameters_digest()
    h=design(c,group)
    w=np.vstack((c.B,c.b))
    labels=np.array([c.catalog.index(v) for x,v,s in group])
    z,stats=optimize(h,w,labels)
    c.B,c.b=z[:-1],z[-1]
    n=stats["turns"]
    c=finish(c,group,seed,parent,init,"v6-block-margin",n,n*len(group),clock)
    return c,stats


def inspect(cell,group,fn):
    from reg94_gate import certificate
    c=restore(cell)
    check(c.supports=={key_digest(x):[s] for x,v,s in group})
    check(c.lineage_sources==sorted(s for x,v,s in group))
    raw=c.probabilities([k for k,y,s in group]).argmax(axis=1)
    tally=[]
    for j,(k,v,s) in enumerate(group):
        result=c.read(k)
        check(result["support_ids"]==[s])
        served=result["abstain"] is None
        tally.append([int(c.catalog[raw[j]]==v),int(served and result["value"]==v),
                      int(served and result["value"]!=v),int(not served)])
    first,second=[list(map(sum,zip(*part,strict=True))) for part in (tally[:24],tally[24:])]
    gate=certificate(fn,c,group)
    n=len(group)-24
    matches=first[1]==24 and second[1]==n and gate["counts"]==[[24]*3,[n]*3]
    return dict(old=first,new=second,passed=matches,gate=gate)
