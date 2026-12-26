"""Exact interval of quadratic risk strengths preserving a given controller."""

import argparse
from fractions import Fraction as Q
import math
import os

import numpy as np

import check_prices as cp
import holdout as h
import hull
import last_fit as fit
import menu
import study as s


MAX=Q(2)
CELLS=range(4)
DEN=64*(1<<52)


def encode(q):
    if q is None:
        return None
    return [str(q.numerator),str(q.denominator)]


def ray(a,b):
    if a<0:
        raise ValueError("not optimal at zero")
    return Q(a,b) if b>0 else None


def witness():
    # A and B are purely illustrative attainable vectors of two equally likely cells.
    a=(Q(1,5),Q(1,20))
    b=(Q(13,100),Q(3,40))
    d=tuple(x-y for x,y in zip(a,b))
    z=ray(sum(d),2*sum(x*y for x,y in zip(a,d)))
    def J(t,k):
        v=[(1-t)*x+t*y for x,y in zip(a,b)]
        u=sum(x*(1-k*x) for x in v)/2
        return u*(1-k*u)
    mix=(4*sum(x*y for x,y in zip(a,d))-sum(d))/(4*sum(x*x for x in d))
    if not (z==Q(30,17) and 0<mix<1 and J(0,1)>J(mix,1)
            and J(mix,2)>J(0,2)>J(1,2)):
        raise ArithmeticError("counterexample")
    return dict(threshold=encode(z),mix=encode(mix),gain=encode(J(mix,2)-J(0,2)))


def test_vector(sums,fold,group,mode,policy,counts):
    law,denom,parts=fold
    if len(policy["support"])!=1 or policy["support"][0]["tickets"]!=1<<48:
        raise ValueError("pure deployment")
    choices=policy["support"][0]["actions"]
    def calc(t,r):
        return cp.vector(sums,group,t,r,False)
    own=[calc(t,r) for t,r in enumerate(choices)]
    total=tuple(sum(v[j] for v in own) for j in CELLS)
    x=tuple(Q(total[j],int(counts[j])*DEN) for j in CELLS)
    if any(v>Q(1,4) for v in x) or tuple(int(n)*DEN for n in counts)!=denom:
        raise ValueError("conditional counts")
    limits=[]
    checked=identical=0
    for t in CELLS:
        for r in cp.programs(mode):
            alt=calc(t,r)
            delta=tuple(p-q for p,q in zip(own[t],alt,strict=True))
            a=sum(delta)
            b=2*sum(v*w for v,w in zip(delta,x,strict=True))
            checked+=1
            if a==b==0:
                identical+=1
            if a-b<0:
                raise ArithmeticError("not optimal at one")
            bound=ray(a,b)
            if bound is not None:
                limits.append((bound,t,r,a,b,delta))
    endpoint=min(limits) if limits else None
    root=endpoint[0] if endpoint else None
    top=MAX if root is None else min(root,MAX)
    # A separate factorization over visible histories checks the endpoint
    # and exhibits a profitable direction beyond it, within the valid domain.
    for k in (0,1,top,(MAX+top)/2):
        grad=[1-2*k*v for v in x]
        scale=math.lcm(*(v.denominator for v in grad))
        slope=tuple(int(scale*v) for v in grad)
        directional=sum(hull.linear(slope,hull.lmo(p,mode,slope)[1]) for p in parts)
        gap=directional-hull.linear(slope,total)
        if (k<=top and gap!=0) or (k>top and gap<=0):
            raise ArithmeticError("factorized verification")
    answer=dict(upper=encode(top),limiting=encode(root),checked=checked,ties=identical)
    if root is not None and root<=MAX:
        q,t,r,a,b,delta=endpoint
        answer.update(band=t,from_rule=choices[t],to_rule=list(r),A=encode(Q(a)),B=encode(b))
        if q<MAX:
            k=(q+MAX)/2
            # Explicit feasible mass and gain. Compare exact inner objectives.
            inv=[Q(d,n) for d,n in zip(delta,denom)]
            curv=k*sum(p*y*y for p,y in zip(law,inv))
            linear=(k*b-a)/(sum(map(int,counts))*DEN)
            alpha=min(Q(1),linear/(2*curv))
            change=alpha*(linear-alpha*curv)
            val=lambda u:sum(p*y*(1-k*y) for p,y in zip(law,u))
            y=[v-alpha*d for v,d in zip(x,inv)]
            diff=val(y)-val(x)
            gain=diff*(1-k*(val(y)+val(x)))
            if diff!=change or gain<=0:
                raise ArithmeticError("profitable switch")
            answer.update(probe=encode(k),fraction=encode(alpha),gain=encode(gain))
    return answer


def run(pin):
    plans,_=fit.sealed(pin)
    base=fit.history("reference")
    rows={}
    check=0
    for seed in fit.SEEDS:
        arm=fit.history(seed)
        summaries=cp.moments(base,arm)
        _,_,v=menu.delivered(base["quality"][:,:,:4],arm["quality"][:,:,:4])
        rows[seed]={m:[] for m in fit.KINDS}
        for b in CELLS:
            take=base["root"]==b
            counts=np.bincount(base["signal"][take],minlength=4)
            fold=hull.fold(base["signal"][take],base["disagree"][take],
                           base["band"][take],v[take],prior=False)
            for m in fit.KINDS:
                node=test_vector(summaries,fold,b,m,plans[seed][m][b],counts)
                rows[seed][m].append(node)
                check+=node["checked"]
    doc=dict(rows=rows,checked=check,plans=pin,source=s.sha(__file__),example=witness())
    print(h.save(fit.last.OUT/"thresholds.json",doc),check,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pin")
    os.umask(0o077)
    run(p.parse_args().pin)
