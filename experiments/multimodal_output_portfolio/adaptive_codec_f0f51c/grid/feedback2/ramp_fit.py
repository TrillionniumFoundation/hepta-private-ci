"""Optimize a single concave piecewise quadratic criterion in the two locked classes."""

from fractions import Fraction as Q
import math
import os
from pathlib import Path

import numpy as np

import check_prices as cp
import holdout as h
import hull
import last_fit as fit
import marginals
import menu
import quadratic as quad
import study as s


ORIGINAL="7be7f18a1a9295a31a847cdecd862c35bde521f7a4055c036df5916ae5bd34d6"
SLOPES="4c3f2f2021f492a0499597b7d5e35c3ed8d3ea2999da25c993c4bf54cf3477aa"
HERE=Path(__file__).resolve().parent
PLAN=HERE/"RAMP_PLAN_ZH.md"
LOCK=fit.last.OUT/"ramp.json"
TICKS=1<<48


def inputs():
    path=fit.last.OUT/"slopes.json"
    if s.sha(path)!=SLOPES:
        raise ValueError("slope certificate")
    data=h.read(path)
    source=data["groups"]["71HS"]["D"][2]["witness"]
    if (data["plans"]!=ORIGINAL or data["source"]!=s.sha(marginals.__file__)
        or source["maximum_ratio"]!=2):
        raise ValueError("witness")
    return dict(base=ORIGINAL,slopes=SLOPES,source=s.sha(__file__),plan=s.sha(PLAN),
                left=source["left"],right=source["right"],ratio=2)


def mix(x,y,t):
    return tuple(a+t*(b-a) for a,b in zip(x,y,strict=True))


def along(x,y,left,right,slope,n):
    def derivative(t):
        return sum(c*(b-a)*slope(v) for c,a,b,v in zip(n,x,y,mix(x,y,t),strict=True))
    if derivative(Q())<=0:
        return Q()
    if derivative(Q(1))>=0:
        return Q(1)
    cuts={Q(),Q(1)}
    for a,b in zip(x,y):
        if a!=b:
            cuts.update(t for c in (left,right) if 0<(t:=(c-a)/(b-a))<1)
    cuts=sorted(cuts)
    for a,b in zip(cuts,cuts[1:]):
        da,db=derivative(a),derivative(b)
        if da>=0 and db<=0:
            t=a if not da else a+(b-a)*da/(da-db)
            if derivative(t)!=0:
                raise ArithmeticError("piecewise derivative")
            return t
    raise ArithmeticError("no line maximum")


def optimize(b,mode,previous,counts,table,parts,left,right):
    value,slope=marginals.ramp(left,right,Q(2))
    n=list(map(int,counts))
    prior=previous["support"]
    if len(prior)!=1 or prior[0]["tickets"]!=TICKS:
        raise ValueError("pure initial")
    rules=[tuple(v) for v in prior[0]["actions"]]
    bank=[{r:cp.vector(table,b,t,r,False) for r in cp.programs(mode)} for t in range(4)]
    def conditional(keys):
        totals=hull.add(bank[t][k] for t,k in enumerate(keys))
        return tuple(Q(y,c*quad.DEN) for y,c in zip(totals,n))
    def score(x):
        return sum(c*value(z) for c,z in zip(n,x))/sum(n)
    def oracle(x):
        grad=[slope(z) for z in x]
        scale=math.lcm(*(v.denominator for v in grad))
        price=tuple(int(v*scale) for v in grad)
        linear=lambda v:hull.linear(price,v)
        keys=[]
        for t in range(4):
            best=max(bank[t],key=lambda k:linear(bank[t][k]))
            alternative,point=hull.lmo(parts[t],mode,price)
            if linear(point)!=linear(bank[t][best]) or bank[t][alternative]!=point:
                raise ArithmeticError("two oracles")
            keys.append(best)
        target=conditional(keys)
        gap=sum(c*g*(w-z) for c,g,w,z in zip(n,grad,target,x))/sum(n)
        return keys,target,gap
    x=conditional(rules)
    candidate,y,start=oracle(x)
    t=along(x,y,left,right,slope,n)
    exact=mix(x,y,t)
    _,_,gap=oracle(exact)
    if gap!=0 or score(exact)<score(x):
        raise ArithmeticError(("additional support needed",b,mode,float(gap)))
    amount=round(t*TICKS)
    delivered=mix(x,y,Q(amount,TICKS))
    _,_,upper=oracle(delivered)
    loss=score(exact)-score(delivered)
    if not 0<=loss<=upper or upper+Q(2,1<<53)>Q(1,10**10):
        raise ArithmeticError("ticket drift")
    rule=[]
    for mass,actions in ((TICKS-amount,rules),(amount,candidate)):
        if mass:
            rule.append(dict(tickets=mass,actions=[list(k) for k in actions]))
    report=dict(group=b,changed=[i for i in range(4) if amount and rules[i]!=candidate[i]],
                tickets=amount,original=float(score(x)),optimum=float(score(exact)),
                initial_gap=float(start),gap=float(upper),quantity=quad.encode(t),
                gain=float(score(delivered)-score(x)),checked=sum(map(len,bank)))
    return dict(mode=mode,support=rule),report


def train():
    if (fit.last.OUT/"graded").exists():
        raise ValueError("already graded")
    meta=inputs()
    prior,_=fit.sealed(ORIGINAL)
    left,right=cp.ratio(meta["left"]),cp.ratio(meta["right"])
    base=fit.history("reference")
    all_models={}
    for seed in fit.SEEDS:
        arm=fit.history(seed)
        table=cp.moments(base,arm)
        _,_,v=menu.delivered(base["quality"][:,:,:4],arm["quality"][:,:,:4])
        row={m:[] for m in fit.KINDS}
        checks={m:[] for m in fit.KINDS}
        for b in range(4):
            pick=base["root"]==b
            n=np.bincount(base["signal"][pick],minlength=4)
            _,_,parts=hull.fold(base["signal"][pick],base["disagree"][pick],
                                base["band"][pick],v[pick],prior=False)
            for m in fit.KINDS:
                plan,verified=optimize(b,m,prior[seed][m][b],n,table,parts,left,right)
                row[m].append(plan)
                checks[m].append(verified)
        all_models[seed]=dict(rules=row,summary=checks)
    print(h.save(LOCK,dict(inputs=meta,rows=all_models)),flush=True)


def read(pin):
    data=h.read(LOCK)
    if s.sha(LOCK)!=pin or data["inputs"]!=inputs():
        raise ValueError("ramp seal")
    return data


if __name__=="__main__":
    os.umask(0o077)
    train()
