"""Exact observations and training-sample distributions under specified latent mixtures."""
from fractions import Fraction as F
from functools import cache
from math import comb,lcm

from ..amplitude.signals import check

SIZES=(2,4,8,16,32,64)
DEPTHS=(0,1,2,3)
SCENARIOS={"balanced":("half","half"),"skewed":("high","high"),
           "shift":("high","low"),"variable":("mixed","mixed")}


def population(name):
    """Law of the conditional expectation of the sign for one fresh owner."""
    if name=="mixed":
        return [(v,F(1,4)) for v in (F(1),F(-1),F(3,5),F(-3,5))]
    pos={"half":F(1,2),"high":F(3,4),"low":F(1,4)}[name]
    return [(F(4,5),pos),(F(-4,5),1-pos)]


def truth(name):
    return tuple(sum(w*(v**i) for v,w in population(name)) for i in range(5))


def tick(total,pair,sign):
    """Local arithmetic only. Requires an authenticated, authorized addition or withdrawal."""
    check(len(total)==3 and len(pair)==2 and type(sign) is int and sign in (-1,1))
    check(all(type(x) is int and x in (-1,1) for x in pair))
    n,s,t=total
    x,y=pair
    out=n+sign,s+sign*(x+y),t+sign*x*y
    check(min(decode(out))>=0)
    return out


def decode(stats):
    n,s,t=stats
    check(all(type(v) is int for v in stats) and n>=0 and (n-t)%2==0)
    first,last=n+t+s,n+t-s
    check(first%4==0 and last%4==0)
    return first//4,(n-t)//2,last//4


def encode(state):
    u,v,w=state
    check(all(type(n) is int and n>=0 for n in state))
    return u+v+w,2*(u-w),u-v+w


def audit():
    stats=removed=0
    for n in SIZES:
        for i in range(n+1):
            for j in range(n-i+1):
                state=i,j,n-i-j
                val=encode(state)
                check(state==decode(val))
                stats+=1
                for idx,pair in enumerate(((1,1),(1,-1),(-1,-1))):
                    if not state[idx]:
                        continue
                    part=list(state)
                    part[idx]-=1
                    left=tick(val,pair,-1)
                    check(encode(part)==left and tick(left,pair,1)==val)
                    check(fit(tuple(part))==fit(decode(left)))
                    check(tick(val,pair[::-1],-1)==left)
                    removed+=1
    return dict(configurations=stats,distinct_removals=removed)


@cache
def fit(state):
    n,s,t=encode(state)
    a=F(s,2*(n+4))
    b=max(a*a,F(t,n+4))
    check(a*a<=b<1)
    return F(1),a,b,a*b,b*b


@cache
def polynomial(depth,k):
    check(0<=k<=depth<=3)
    values=[1]
    for sign in (1,)*k+(-1,)*(depth-k):
        values=[a+sign*b for a,b in zip(values+[0],[0]+values,strict=True)]
    return tuple(values)


def history(mu,depth,k):
    """Joint mass for k agreements in d observations and the following sign, plus first."""
    coeff=polynomial(depth,k)
    mass=sum(v*mu[j] for j,v in enumerate(coeff))
    signed=sum(v*mu[j+1] for j,v in enumerate(coeff))
    scale=F(comb(depth,k),2**(depth+1))
    plus=scale*(mass+signed)
    minus=scale*(mass-signed)
    check(plus>=0 and minus>=0)
    return plus,minus


@cache
def posterior(mu,depth,k):
    a,b=history(mu,depth,k)
    check(a+b>0)
    return a/(a+b)


def common(weights):
    denominator=lcm(*(p.denominator for p in weights))
    nums=tuple(int(p*denominator) for p in weights)
    check(min(nums)>=0 and sum(nums)==denominator)
    return nums,denominator


@cache
def sample(name,n,duplicate=False):
    mu=truth(name)
    masses=[sum(history(mu,2,k)) for k in (2,1,0)]
    (x,y,z),den=common(masses)
    if duplicate:
        return (((n,0,0),x),((0,n,0),y),((0,0,n),z)),den
    weight=[]
    for i in range(n+1):
        for j in range(n-i+1):
            k=n-i-j
            mass=comb(n,i)*comb(n-i,j)*x**i*y**j*z**k
            weight.append(((i,j,k),mass))
    check(sum(v for _,v in weight)==den**n)
    return tuple(weight),den**n
