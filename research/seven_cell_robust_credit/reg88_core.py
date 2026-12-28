"""Exact finite-population comparison for the prediction path of a proposed update."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import comb
from lineage_source import check
from reg83_cpu import solve,nearest
from reg84_cases import Q,WEIGHTS,PROJECTS

LEVELS=range(len(WEIGHTS))
LIMIT=20*24*len(PROJECTS)


def stats(items):
    # Only the disclosed prefix enters these counts.
    out=[[0,0] for _ in PROJECTS]
    for batch in items:
        for g,t in batch:
            out[g][0]+=3
            out[g][1]+=sum(t[:3])
    return out


def context(past,g,w):
    m,u=past[g]
    n=sum(v for j,(v,z) in enumerate(past) if j!=g)
    z=sum(r for j,(v,r) in enumerate(past) if j!=g)
    strength=WEIGHTS[w]
    return m+strength,u+(2*(z+1)*strength+n+2)//(2*n+4)


@lru_cache(None)
def menu(state):
    n,u=state
    p=nearest((u+1)*Q,n+2)
    return tuple(solve(Q,u+1+a,n+2-u-a,p) for a in (0,1))


@lru_cache(None)
def classes(state):
    # Sum, not mean, over ordered quadruples with the same positive count.
    table=menu(state)
    losses=[0]*5
    for a,b,d,c in product((0,1),repeat=4):
        losses[a+b+d+c]+=(table[a][b+d]-c*Q)**2
    return tuple(losses)


@lru_cache(None)
def plausible(n,m,u):
    check(0<=u<=m<=n)
    base=comb(n,m)
    kept=[]
    for k in range(u,u+n-m+1):
        if LIMIT*(m+1)*comb(k,u)*comb(n-k,m-u)>base:
            kept.append(k)
    check(kept)
    return tuple(kept)


@lru_cache(None)
def weights(n,success):
    check(4<=n and 0<=success<=n)
    # Multiplicity for each ordered binary string.
    x,y=success,n-success
    return (y*(y-1)*(y-2)*(y-3),x*y*(y-1)*(y-2),x*(x-1)*y*(y-1),
            x*(x-1)*(x-2)*y,x*(x-1)*(x-2)*(x-3))


def curve(n,u,m,base,alt):
    # All common denominators are independent of K and the proposal.
    changes=[a-b for b,a in zip(classes(base),classes(alt),strict=True)]
    remain=n-m
    denom=remain*(remain-1)*(remain-2)*(remain-3)*Q*Q
    values=[sum(w*t for w,t in zip(weights(remain,k-u),changes,strict=True))
            for k in plausible(n,m,u)]
    return F(min(values),denom),F(max(values),denom)


def risk(past,totals,next_size,baseline,candidate):
    lo=hi=F(0)
    for g,size in enumerate(next_size):
        if not size:
            continue
        m,u=past[g]
        lower,upper=curve(totals[g],u,m,context(past,g,baseline),context(past,g,candidate))
        lo+=size*lower
        hi+=size*upper
    return lo/sum(next_size),hi/sum(next_size)


def bounds(past,totals,sizes,current):
    return {k:risk(past,totals,sizes,current,k) for k in LEVELS if abs(k-current)<=1}


def suggest(current,limits):
    check(limits[current]==(0,0))
    return min(limits,key=lambda i:(limits[i][1],i!=current,i))
