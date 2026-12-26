"""Sharp relative-slope interval for any increasing concave inner transform."""

import argparse
from fractions import Fraction as Q
import os

import numpy as np

import check_prices as cp
import holdout as h
import last_fit as fit
import quadratic as quad
import study as s


def ratio(base,cumulative):
    return None if cumulative>=0 else 1+Q(base,-cumulative)


def partitions(x):
    return [tuple(j for j,v in enumerate(x) if v<=k) for k in sorted(set(x))[:-1]]


def ramp(left,right,k):
    # Normalized to unit maximal marginal weight, with F(0)=0.
    def integral(z):
        a=max(Q(0),min(z,right)-left)
        return z-(1-1/k)*(a*a/(2*(right-left))+max(Q(0),z-right))
    def value(z):
        return integral(z)-integral(Q(0))
    def slope(z):
        return 1-(1-1/k)*max(Q(0),min(Q(1),(z-left)/(right-left)))
    return value,slope


def switch(x,n,entry):
    critical,t,choice,subset,delta=entry
    k=Q(critical.numerator//critical.denominator+1)
    low=max(x[j] for j in subset)
    high=min(x[j] for j in range(4) if j not in subset)
    span=high-low
    left=low+span/3
    right=high-span/3
    value,slope=ramp(left,right,k)
    movement=[-Q(d,quad.DEN*c) for d,c in zip(delta,n)]
    capacity=min(Q(1),span/(4*max(map(abs,movement))))
    amount=Q(int(capacity*(1<<48)),1<<48)
    y=tuple(a+amount*b for a,b in zip(x,movement))
    def J(r):
        return sum(c*value(z) for c,z in zip(n,r))/sum(n)
    gain=J(y)-J(x)
    expectation=amount*sum(slope(z)*v*c for z,v,c in zip(x,movement,n))/sum(n)
    if gain!=expectation or gain<=0 or amount>1 or any(slope(z)!=slope(w) for z,w in zip(x,y)):
        raise ArithmeticError("explicit witness")
    return dict(band=t,choice=choice,lower=list(subset),maximum_ratio=int(k),
                left=quad.encode(left),right=quad.encode(right),mass=quad.encode(amount),
                gain=quad.encode(gain),after=quad.encode(J(y)),before=quad.encode(J(x)))


def analyze(table,b,m,plans,n):
    if len(plans["support"])!=1 or plans["support"][0]["tickets"]!=1<<48:
        raise ValueError("single action")
    rules=plans["support"][0]["actions"]
    existing=[cp.vector(table,b,t,r,False) for t,r in enumerate(rules)]
    x=tuple(Q(sum(v[j] for v in existing),n[j]*quad.DEN) for j in range(4))
    blocks=partitions(x)
    candidates=[]
    checked=0
    alternative=[]
    for t,row in enumerate(existing):
        for r in cp.programs(m):
            v=cp.vector(table,b,t,r,False)
            d=tuple(a-z for a,z in zip(row,v))
            a=sum(d)
            if a<0:
                raise ArithmeticError("linear reference")
            alternative.append(d)
            for group in blocks:
                bound=ratio(a,sum(d[j] for j in group))
                if bound is not None:
                    candidates.append((bound,t,r,group,d))
            checked+=1
    report=dict(checked=checked,distinct=len(set(x)),utility=[quad.encode(v) for v in x],
                counts=n,bound=None)
    if not candidates:
        return report
    first=min(candidates)
    bound=first[0]
    # Evaluate every extreme ray at the exact ratio using integer arithmetic.
    closest=None
    for group in blocks:
        slopes=[bound.numerator if j in group else bound.denominator for j in range(4)]
        diff=[sum(u*w for u,w in zip(d,slopes)) for d in alternative if any(d)]
        if diff:
            closest=min(diff) if closest is None else min(closest,min(diff))
    if closest!=0:
        raise ArithmeticError("sharp endpoint")
    demonstration=switch(x,n,first)
    demonstration["replaces"]=rules[demonstration["band"]]
    report.update(bound=quad.encode(bound),witness=demonstration)
    return report


def run(pin):
    plans,_=fit.sealed(pin)
    base=fit.history("reference")
    data={}
    tested=0
    for seed in fit.SEEDS:
        sums=cp.moments(base,fit.history(seed))
        rows={k:[] for k in fit.KINDS}
        for b in range(4):
            n=np.bincount(base["signal"][base["root"]==b],minlength=4).tolist()
            for m in fit.KINDS:
                report=analyze(sums,b,m,plans[seed][m][b],n)
                tested+=report["checked"]
                rows[m].append(report)
        data[seed]=rows
    if tested!=5088 or partitions((Q(2),Q(1),Q(1),Q(2)))!=[(1,2)]:
        raise ArithmeticError("menu or ties")
    doc=dict(plans=pin,source=s.sha(__file__),integer=s.sha(quad.__file__),groups=data,total=tested)
    print(h.save(fit.last.OUT/"slopes.json",doc),tested,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pin")
    os.umask(0o077)
    run(p.parse_args().pin)
