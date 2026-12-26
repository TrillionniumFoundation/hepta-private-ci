"""A two-stage filter for fixed-count learning with a downside constraint."""
from functools import lru_cache
from math import lcm
import json
from .excursions import binomial,split
from .fixed import (MASS,B,FULL,CAP,F,PILOT,OWNERS,D,upper,check,tails,menu,summary)

N=2176
FIRST=35
BANDS=((238,116),(245,84),(249,70),(251,60),(253,52),(255,46),
       (257,41),(260,37),(264,31),(268,25),(274,19),(N+1,15))
TABLE=tuple((c,f) for _,c,f,k in menu())


def size(errors):
    check(type(errors) is int and 0<=errors<=N)
    return next(k for end,k in BANDS if errors<end)


@lru_cache(maxsize=32)
def admit(k):
    check(type(k) is int and 1<=k<=len(TABLE))
    return frozenset(TABLE[:k])


@lru_cache(maxsize=32)
def prefix(n):
    # Count all early mistakes including independent tie coins. Round down.
    check(256<=n<B)
    mass,_,hi=binomial(n,1-FULL)
    out=[0]*(n+1)
    for w in range((n+1)//2):
        prob=MASS*mass[w][0]//hi[-1]
        if not prob:
            continue
        row,total=split(n,w,40)
        for t,v in enumerate(row):
            out[w+t]+=prob*v//total
    check(sum(out)<=MASS)
    return out


@lru_cache(maxsize=32)
def suffix(n):
    mass,_,hi=binomial(B-n,1-FULL)
    return [MASS*x//hi[-1] for x,y in mass]


def conditional(n,first,rest,e,weights):
    choices=(*first[0],*first[1],*rest[0],*rest[1])
    scale=lcm(*(x.denominator for x in choices))
    a,b,c,d,p,q,r,s=[int(x*scale) for x in choices]
    mean=a*(n-e)+c*e+p*(B-n)
    variance=b*(n-e)+d*e+q*(B-n)
    total=0
    for z,h in weights:
        mu=mean+(r-p)*z
        var=(variance+(s-q)*z)*scale
        check(var>0)
        total+=h*(D if mu<0 else -((-D*var)//(var+mu*mu)))
    return total


def evaluate():
    rows=menu()
    first=summary(rows[:FIRST])
    rest={k:summary(rows[:k]) for end,k in BANDS}
    m=B-N
    check(sorted(TABLE)==sorted(set(TABLE)))
    check(4*FULL*(1-FULL)<F(4,9))
    tie=B*F(2,3)**N
    a=prefix(N)
    z=suffix(N)
    weights=[(j,h) for j,h in enumerate(z) if h]
    total=0
    worst=max(m/v[2] for v in rest.values())
    delay=N/first[2]+F(MASS-sum(a),MASS)*worst
    by={k:0 for k in rest}
    for e,h in enumerate(a):
        if not h:
            continue
        k=size(e)
        by[k]+=h
        total+=h*conditional(N,first,rest[k],e,weights)
        delay+=F(h,MASS)*m/rest[k][2]
    missing=1-F(sum(a)*sum(z),MASS*MASS)
    single=F(total,MASS*MASS*D)+missing+tie
    cut=137000
    late=1-tails(cut,first[2],N-1)[0][0]
    late+=1-tails(CAP-cut,min(v[2] for v in rest.values()),m-1)[0][0]
    short=1-tails((OWNERS-1)*PILOT,FULL,119)[0][0]
    joint=1-(1-single)**OWNERS+OWNERS*late+short
    check(0<single<1 and joint<F(1,20))
    return dict(b=B,n=N,first=FIRST,bands=BANDS,cut=cut,unit=D,
                single_upper=upper(single),joint_upper=upper(joint),
                tie_upper=upper(tie),late_upper=upper(late),short_upper=upper(short),
                missing_upper=upper(missing),expected_arrivals_ceiling=-(-delay//1),
                expected_arrivals_upper=str(delay),payment=False,
                probabilities_lower={str(k):v*D//MASS for k,v in by.items()})


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2,sort_keys=True))
