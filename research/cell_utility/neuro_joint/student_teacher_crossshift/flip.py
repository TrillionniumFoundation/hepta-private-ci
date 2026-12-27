"""A single unobserved sign jump can erase absolute direction without erasing the partition."""
from bisect import bisect_left
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
import json
from math import gcd
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import reset as u

r,v,check=u.r,u.r.v,u.check
RATES=u.RATES[:-1]
CHANGES=(0,6,10,5,9,15)
# With reference labels ++--, the allowed changes are none, 12, 13, 02, 03, all.
PINS=(0,2,4,6)
WEAK=tuple((3**max(0,k),3**max(0,-k),weight) for k,weight in r.residual().items())
DENOM=6**12
FACTORS=tuple(3**j for j in range(19))
LIMITS=tuple(v.loss(1,3**(9-i)) if i<10 else v.loss(3**(i-9),1) for i in range(19))
INTERVAL=tuple([2*sum(v.COSTS.values())]+[v.loss(2*a,3**9) for a in FACTORS])


def odds(a,b):
    check(a>0 and b>=0)
    if not b:
        return 0
    # Compare a / b with 3 ** j for -9 <= j <= 9 without logarithms or rounding.
    x=a*3**9
    q,rem=divmod(x,b)
    k=bisect_left(FACTORS,q+int(rem!=0))
    if not rem and k<19 and FACTORS[k]==q:
        return LIMITS[k]
    return INTERVAL[k]


def normalize(row):
    scale=gcd(*row)
    check(scale>0)
    return tuple(z//scale for z in row)


def likelihood(state):
    return normalize([0 if any(x==v.HARD and difference>>j&1 for j,x in enumerate(state))
        else 3**sum(max(0,x*(-1 if difference>>j&1 else 1))
            for j,x in enumerate(state) if x!=v.HARD) for difference in CHANGES])


def posterior(law,rate):
    # First condition on the actual jump for evaluation, then apply the Bayesian mixture.
    n,d=rate.numerator,rate.denominator
    result=Counter()
    for weights,count in law.items():
        x=normalize([(d-n)*a+n*b for a,b in zip(weights,reversed(weights),strict=True)])
        result[x]+=count*(d-n)
        if n:
            result[x[::-1]]+=count*n
    check(sum(result.values())==sum(law.values())*d)
    return result


@lru_cache(250000)
def weak(a,b,c,d):
    # The weak-only group can target either side. Arguments are posterior masses
    # partitioned on two predicates, "target flips" and "new observation's cue flips".
    if c+d==0:
        return 0
    return sum(n*odds(a*positive+b*negative,c*positive+d*negative)
               for positive,negative,n in WEAK)


def groups(pin):
    return tuple(tuple(i for i,z in enumerate(CHANGES) if not z&pin and
                 int(bool(z&1))*2+int(bool(z>>j&1))==k)
                 for j in range(4) if not pin>>j&1 for k in range(4))


INDEX={pin:groups(pin) for pin in PINS}


@lru_cache(100000)
def detail(masses):
    result=[]
    for pin in PINS:
        packed=[sum(masses[i] for i in group) for group in INDEX[pin]]
        first=odds(packed[0]+packed[1],packed[2]+packed[3])
        extra=sum(weak(*normalize(packed[i:i+4])) for i in range(0,len(packed),4))
        result.extend((first,extra))
    return result


def terms(trials):
    sums=[0]*8
    for masses,w in trials.items():
        for i,z in enumerate(detail(masses)):
            sums[i]+=z*w
    first,second=[],[]
    for i,pin in enumerate(PINS):
        scale=sum(trials.values())*v.SCALE
        first.append(F(sums[2*i],scale))
        second.append(F(sums[2*i+1],scale*(4-pin.bit_count())*DENOM))
    def reduce(values):
        a,b,c,d=values
        return (a,(b+2*c)/3,2*d/3)
    return reduce(first),reduce(second)


def run():
    tick=process_time_ns(),perf_counter_ns()
    original,more,seal=u.reading()
    panels={}
    for kind in original["panels"]:
        solo=kind=="one_group"
        answers={}
        anchor=None
        for n,states in v.orders(solo,12):
            law=Counter()
            for row,w in states.items():
                law[likelihood(row)]+=w
            trial={}
            for rate in RATES:
                mixed=posterior(law,rate)
                hypothesis=terms(mixed)
                if n==0:
                    anchor=hypothesis
                if rate==0:
                    expected=u.interval(original,more,kind,n)
                    check(tuple(zip(*hypothesis,strict=True))==expected)
                if rate==F(1,2) and (solo or n==1):
                    check(hypothesis==anchor)
                lo,hi=r.bracket(hypothesis,None)
                x,y=r.bracket(anchor,None)
                price=v.UNIT*n
                lower=max(0,x-hi)-price
                upper=y-lo-price
                if not n or rate==F(1,2) and (solo or n==1):
                    lower=upper=-price
                record=dict(odds_classes=len(mixed),first=hypothesis[0],weak=hypothesis[1],
                    lower=lower,upper=upper,sign=int(lower>0)-int(upper<=0))
                if n==0:
                    record["sign"]=0
                trial[str(rate)]=record
            answers[n]=trial
        panels[kind]=answers
    for k in (13,14,15):
        check(F(more["panels"]["independent_groups"]["results"][str(k)]["balanced"]["net"]["high"])<0)
    check(panels["one_group"][1]==panels["independent_groups"][1])
    return dict(refined=seal,panels=panels,excluded_by_garbling_from=13),dict(
        total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]],
        odds=detail.cache_info()._asdict(),weak=weak.cache_info()._asdict())


if __name__=="__main__":
    check(len(sys.argv)==2)
    results,timing=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(results,sort_keys=True,indent=2,default=str))
