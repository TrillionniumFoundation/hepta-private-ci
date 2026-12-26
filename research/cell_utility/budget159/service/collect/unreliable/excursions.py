"""Turn majority mistakes into a finite fixed-count risk bound using excursion counts."""
from fractions import Fraction as F
from functools import lru_cache
from math import comb
import json
from .risk import (FULL,LEVELS,D,lower,upper,moments,cantelli,binomial,
                   B,OWNERS,PILOT,tails,check)

MASS=1<<96
CAP=1024*512


def visits(n,w,limit):
    # Paths with positive endpoint, j departures from zero (time zero included).
    check(0<=2*w<n and limit>=1)
    d=n-2*w
    total=comb(n,w)
    value,rem=divmod(d*total,n)
    check(not rem)
    for j in range(1,min(limit,w+1)+1):
        yield j,value
        if j==w+1:
            return
        value,rem=divmod(value*2*(w-j+1)*(d+j),(n-j)*(d+j-1))
        check(not rem)


def split(n,w,limit):
    # Numerators for the number of wrong predictions when tied.
    vals=[0]*(limit+1)
    for j,paths in visits(n,w,limit):
        factor=paths<<(limit-j)
        for errors in range(j+1):
            vals[errors]+=factor*comb(j,errors)
    total=comb(n,w)<<limit
    check(sum(vals)<=total)
    return vals,total


@lru_cache(maxsize=1)
def error_mass():
    m,_,hi=binomial(B,1-FULL)
    out=[0]*(B+1)
    for w in range(801):
        prob=MASS*m[w][0]//hi[-1]
        if not prob:
            continue
        row,total=split(B,w,40)
        for t,mass in enumerate(row):
            out[w+t]+=prob*mass//total
    check(sum(out)<=MASS)
    return out


def evaluate(level,summary=None):
    pos,neg,rate,fail=moments(level) if summary is None else summary
    probabilities=error_mass()
    residual=F(MASS-sum(probabilities),MASS)
    check(residual<F(1,10**17))
    lo=0
    hi=0
    for w,x in enumerate(probabilities):
        if not x:
            continue
        mean,variance=[(B-w)*a+w*b for a,b in zip(pos,neg,strict=True)]
        u,v=cantelli(mean,variance)
        lo+=x*lower(u)
        hi+=x*upper(v)
    # The retained error submeasure is supported below 1000 errors.
    check(not any(probabilities[1001:]))
    crowded=tails(39999,rate,B-1)[0][1]
    late=tails(B+1000,fail,1000)[0][1] if fail else F()
    incomplete=1-tails(CAP,rate,B-1)[0][0]
    short=1-tails((OWNERS-1)*PILOT,FULL,119)[0][0]
    single_low=F(lo,MASS*D)-crowded-late
    single_high=F(hi,MASS*D)+residual
    check(0<=single_low<=single_high<=1)
    extra=short+OWNERS*incomplete
    return dict(single_full_low=lower(single_low),single_full_high=upper(single_high),
                any_low=lower(1-(1-single_low)**OWNERS-extra),
                any_high=upper(1-(1-single_high)**OWNERS+extra),
                excluded_upper=upper(crowded+late),incomplete_upper=upper(incomplete),
                pilot_upper=upper(short),arrivals=str(B/rate),delivered_rate=str(rate))


def run():
    rows={str(t):evaluate(t) for t in LEVELS}
    mass=error_mass()
    return dict(rows=rows,p=str(FULL),b=B,m=OWNERS,unit=D,cap=CAP,
                omitted=str(F(MASS-sum(mass),MASS)),payment=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
