"""A single deadline read with sign learned from previous terminal receipts."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from ..terminal.feedback.solver import check

# Unit of price 1/800. Durations in quarter ticks, latency in 1/200.
FEES=(8,40,96)
FAIL=(0,10,25)
WEIGHTS=(1,2,4)
FULL=F(293,330)
LEVELS=(F(7,8),F(22,25),F(177,200),FULL)
TOTAL=4**6*6**2*3*3*3


def margin(c,f,p):
    check(14<=c<=240 and f in FAIL)
    a=(100-f)*(5600+5*c)
    b=4800*(101-f)+600*c
    return a*p-b


@lru_cache(maxsize=1)
def counts():
    durations=Counter(map(sum,product((1,2,3,6),repeat=6)))
    # Each late slot has three unavailable atoms and three price atoms.
    slots=(0,0,0,*FEES)
    prices=Counter(min(x for x in pair if x) for pair in product(slots,repeat=2) if any(pair))
    masses=Counter()
    for d,v in durations.items():
        for r,u in prices.items():
            for w,f in product(WEIGHTS,FAIL):
                masses[d*w+r,f]+=u*v
    check(sum(masses.values())*4==TOTAL)
    return tuple(sorted((c,f,v) for (c,f),v in masses.items()))


def terms(level):
    chosen=[(c,f,n) for c,f,n in counts() if margin(c,f,level)>0]
    a=sum(n*(100-f)*(5600+5*c) for c,f,n in chosen)
    b=sum(n*(4800*(101-f)+600*c) for c,f,n in chosen)
    check(a>0)
    return dict(groups=len(chosen),a=a,b=b,breakeven=F(b,a),
                pointwise=max(F(4800*(101-f)+600*c,(100-f)*(5600+5*c)) for c,f,n in chosen),
                reads=F(sum(n for _,_,n in chosen),TOTAL),
                submitted=F(sum(n*(100-f) for _,f,n in chosen),100*TOTAL))


def integrate(level,p):
    check(type(p) is F and 0<=p<=1)
    pmf=Counter()
    calls=F(1)
    neg=F(0)
    for c,f,n in counts():
        if margin(c,f,level)<=0:
            continue
        charge=F(c,800)
        mass=F(n,TOTAL)
        delivered=mass*(1-F(f,100))
        calls+=6*mass
        pmf[charge]+=mass-delivered
        pmf[1+charge]+=delivered*(1-p)
        pmf[-1+charge]+=delivered*p
    pmf[0]=1-sum(pmf.values())
    check(min(pmf.values())>=0 and pmf[0]>=F(3,4))
    remaining=F(1,20)
    worst=F(0)
    for loss,probability in sorted(pmf.items(),reverse=True):
        weight=min(remaining,probability)
        remaining-=weight
        worst+=loss*weight
        if loss>0:
            neg+=probability
    check(remaining==0)
    mean=-sum(k*v for k,v in pmf.items())
    j=mean-5*worst-(calls-1)/100
    t=terms(level)
    bound=(p*t["a"]-t["b"])/(80000*TOTAL)
    check(j>=bound and (neg>F(1,20) or j==bound))
    return dict(mean=mean,calls=calls,negative=neg,cvar=20*worst,
                gain=j,support=bound,completion=t["submitted"])


def discrete(pub):
    def units(x,k,domain):
        val=round(k*x)
        check(val in domain and x==val/k)
        return val
    check(pub["deadline"]==pub["target_tick"]==6 and pub["initial_budget"]==3)
    check(all(len(pub[k])==6 for k in ("duration","read_price","read_delay","reliability")))
    durations=sum(units(v,4,(1,2,3,6)) for v in pub["duration"])
    fee=durations*units(pub["latency_price"],200,WEIGHTS)
    f=units(pub["failure_probability"],100,FAIL)
    check(all(v in (1,2) for v in pub["read_delay"]))
    ready=[(fee+units(pub["read_price"][j],800,FEES),j) for j in (4,5)
           if j+pub["read_delay"][j]==6]
    if not ready or pub["reliability"][-1]!=.9:
        return None
    c,j=min(ready)
    return c,f,j


def plan(pub,level):
    info=discrete(pub)
    if not level or info is None or margin(*info[:2],level)<=0:
        return None
    return info[-1]
