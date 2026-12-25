"""Integer/rational bounds on a dynamic optimum and a strict concave-order reversal."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import factorial
import json

Q = tuple(F(i,100) for i in [95,84,59,26])
P = tuple(F(i,100) for i in [61,35,90,24])
PRICE = [4,8,8,16]
STEPS=24
D=1<<70


def cash(i,s,j,t):
    costs=32+(8+PRICE[i-1] if i else 0)+(PRICE[j-1] if j else 1)
    x=list(Q)
    if i and s:
        x[i-1]=F(1)
    if j and t:
        x[j-1]=F(1)
    return sum(x)/8+min(x)/2-F(costs,256)


@lru_cache(None)
def exponential(x):
    if abs(x)>2:
        raise ValueError("Taylor bound")
    t=sum(x**k/factorial(k) for k in range(STEPS+1))
    r=8*abs(x)**(STEPS+1)/factorial(STEPS+1)
    return t-r,t+r


def bracket_power(x,p):
    # Return bounds for x**(u/v), with exact integer comparisons.
    u,v=p.numerator,p.denominator
    if not 0<x<2 or not 0<p<=1:
        raise ValueError("power domain")
    target=x.numerator**u*D**v
    div=x.denominator**u
    lo,hi=0,2*D
    while hi-lo>1:
        m=(lo+hi)//2
        if m**v*div<=target:
            lo=m
        else:
            hi=m
    return F(lo,D),F(hi,D)


def integrate(p,x,y):
    return tuple((1-p)*a+p*b for a,b in zip(x,y,strict=True))


@lru_cache(None)
def second(i,s,j):
    if j==0:
        return exponential(-cash(i,s,0,0))
    e=1+F(8+PRICE[i-1],40)
    a,b=integrate(P[j-1],exponential(-e*cash(i,s,j,0)),
                  exponential(-e*cash(i,s,j,1)))
    return bracket_power(a,1/e)[0], bracket_power(b,1/e)[1]


def proof():
    values={(0,0,0):exponential(-cash(0,0,0,0))}
    for i in range(1,5):
        for j,k in product(range(5),repeat=2):
            values[i,j,k]=integrate(P[i-1],second(i,0,j),second(i,1,k))
    winner=(4,3,3)
    best=values[winner]
    rival=min((x,k) for k,(x,_) in values.items() if k!=winner)
    # log(rival/best) > 0.00153. e^(-U) is minimized.
    assert len(values)==101
    assert best[1]*exponential(F(153,100000))[1] < rival[0]
    assert exponential(-F(332657,1000000))[1] < best[0]
    assert best[1] < exponential(-F(332656,1000000))[0]
    for s,t in product((0,1),repeat=2):
        assert cash(4,s,3,t)==cash(3,t,4,s)
    # Same plan in the opposite order, then replace video by audio if audio failed.
    a=[cash(3,0,4,t) for t in (0,1)]
    b=[cash(3,0,3,t) for t in (0,1)]
    ea=(1-P[3])*a[0]+P[3]*a[1]
    eb=(1-P[2])*b[0]+P[2]*b[1]
    assert a[0]<b[0]<b[1]<a[1] and ea<eb
    assert (eb-ea)*(1-P[2])==F(623,400000)
    return dict(policies=len(values),unique=list(winner),runner_by_lower_bound=list(rival[1]),
          dynamic_utility_strict_bounds=['0.332656','0.332657'],
          strict_dynamic_gap_above='0.00153',conditional_video=list(map(str,a)),
          conditional_audio=list(map(str,b)),mean_increase=str((eb-ea)*(1-P[2])))


if __name__=='__main__':
    print(json.dumps(proof(),sort_keys=True,indent=2))
