"""Sharp score-space completion for a pair changing only the delivered word."""

import argparse
import math
import os
from pathlib import Path

import numpy as np

import holdout as h
import omission
import paired_loss
import third_grade as assess


P=7/3
BETA=math.exp(-.5)
LO=math.exp(-1.5)
PAIRS=(("W","B"),("W","S"),("W","T"),("S","B"),("W2","S2"),("W2","T2"))


def concavity(counts,m):
    if counts.shape!=(4,4) or counts.min()<=0 or m<0:
        raise ValueError("observed law")
    f=math.exp(1/32)
    e=(f-1)/4
    positive=.625*BETA*P*(P-1)*LO**(P-2)*.5
    r=m/(m+counts.min())
    s=m/(m+counts.sum(1).min())
    penalty=f/2*((1+2*e*(1+e))*r+(1+2*e)**2*s)
    if positive-penalty<=0:
        raise ArithmeticError("joint concavity not certified here")
    return float(positive-penalty)


def upper(n,u,v,k,fee):
    # n,u,v have four elements. k lists feasible additions to one root.
    # On the left all new words are correct, on the right all are wrong.
    a=k*(fee/4)
    size=k+n
    N=size.sum(1,keepdims=True)
    left=u+k*.25
    right=v+k*.25
    if (
        not ((size>0).all() and (k>=0).all())
        or np.any(u>n/4) or np.any(v>n/4)
        or np.any(u<n*(1-fee)/4-1e-12) or np.any(v<n*(1-fee)/4-1e-12)
    ):
        raise ValueError("mass range")

    def at(x):
        y=left-a*BETA*x**P
        z=right-a*x
        I=(y-y*y/size).sum(1,keepdims=True)
        J=(z-z*z/size).sum(1,keepdims=True)
        return (I-J)*(1-(I+J)/N),1-2*I/N,1-2*J/N

    def slope(x,p,q):
        return (q*(1-2*(right-a*x)/size)
                -p*BETA*P*x**(P-1)*(1-2*(left-a*BETA*x**P)/size))

    x=np.ones_like(a)
    for step in range(12):
        _,p,q=at(x)
        low=np.full_like(a,LO)
        high=np.ones_like(a)
        for _ in range(38):
            y=(low+high)*.5
            go=slope(y,p,q)>0
            low=np.where(go,y,low)
            high=np.where(go,high,y)
        x=(low+high)*.5
        value,p,q=at(x)
        grad=a*slope(x,p,q)
        slack=np.maximum(grad*(LO-x),grad*(1-x)).sum(1)
        if not np.isfinite(slack).all() or np.min(slack)<0:
            raise ArithmeticError("tangent")
        if slack.max()<=1e-9:
            break
    if slack.max()>1e-7:
        raise ArithmeticError("loose upper bound")
    return value.ravel(),slack,step+1


def maximize(counts,left,right,grid,additions,lookup):
    # Independent score assignments across seeds, common counts everywhere.
    if left.shape!=right.shape or left.shape!=(3,4,4):
        raise ValueError("arms")
    curves=np.zeros((2,len(grid.cells),2))
    greatest=0.
    steps=0
    for b in range(4):
        fee=math.exp((b//2)/32)
        one=np.zeros((len(additions),2))
        for a,c in zip(left,right,strict=True):
            attainable,residual,it=upper(counts[b],a[b],c[b],additions,fee)
            one[:,0]+=attainable
            one[:,1]+=attainable+residual
            greatest=max(greatest,float(residual.max()))
            steps=max(steps,it)
        curves[b//2]+=one[lookup[:,b%2]]
    curves/=len(left)*(counts.sum()+grid.extra*2)
    # Maximize over two confidence splits with the same four signal totals.
    ids=np.maximum.reduceat(curves,grid.begin,axis=1).sum(0)
    value,limit=ids.max(0).tolist()
    if value>limit+1e-14 or limit-value>1e-10:
        raise ArithmeticError("missed optimum")
    return dict(feasible=value,bound=limit,root_gap=greatest,iterations=steps)


def run(out,score):
    report=h.read(out/"scores.json")
    if (
        h.rg.sha(out/"scores.json")!=score
        or h.rg.sha(assess.ADMISSION)!=report["admission"]
    ):
        raise ValueError("scores")
    sources=h.read(assess.ADMISSION)
    extra=sources["selected"]-sources["admitted"]
    ledger=h.bundle(out/"paired.npz",report["paired"])
    counts=ledger["actor_count"].sum(0).reshape(4,4)
    if counts.tolist()!=report["cells"] or counts.sum()!=2*sources["admitted"]:
        raise ArithmeticError("population")
    m=concavity(counts,extra)
    grid=omission.layout(extra)
    items,lookup=paired_loss.compress(grid)
    empty=omission.layout(0)
    zero,zmap=paired_loss.compress(empty)
    summary={}
    for a,b in PAIRS:
        label=a+"_minus_"+b
        observed=report["comparisons"]["market"]["differences"][label]["difference"]
        x,y=[ledger["market_"+key+"_actor_mass"].sum(1).reshape(3,4,4) for key in (a,b)]
        check=maximize(counts,x,y,empty,zero,zmap)
        if abs(check["feasible"]-observed)>2e-14:
            raise ArithmeticError("empty addition")
        hi=maximize(counts,x,y,grid,items,lookup)
        neg=maximize(counts,y,x,grid,items,lookup)
        summary[label]=dict(
            observed=observed,range=[-neg["bound"],hi["bound"]],
            feasible=[-neg["feasible"],hi["feasible"]],upper=hi,reverse=neg,
        )
        print(label,summary[label]["range"],flush=True)
    result=dict(
        score=score,paired=report["paired"],missing=extra,
        extra_layouts=len(grid.cells),signal_histograms=len(grid.begin),unique_root_counts=len(items),
        paired_histograms=int(np.square(np.diff(np.r_[grid.begin,len(grid.cells)])).sum()),
        lower_curvature=m,intervals=summary,
        code={Path(p).name:h.rg.sha(Path(p)) for p in (
            __file__,omission.__file__,paired_loss.__file__
        )},
    )
    print(h.save(out/"missing.json",result),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("score")
    os.umask(0o077)
    run(**vars(p.parse_args()))
