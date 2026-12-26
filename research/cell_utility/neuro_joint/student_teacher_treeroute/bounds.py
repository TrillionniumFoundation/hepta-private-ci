"""Optimal weighted placement, exact random placement variance and worst-case frequency drift."""
from fractions import Fraction as F
from hashlib import sha256
from math import sqrt

from . import dynamic as d

check=d.check
RADII=(F(0),F(1,100),F(1,20),F(1,10),F(1,4),F(1))


def depth(i):
    check(i>=1)
    return (i+1).bit_length()-1


def profile(order):
    return {who:depth(i+1) for i,who in enumerate(order)}


def by_weight(weights):
    return tuple(sorted(weights,key=lambda i:(-weights[i],i)))


def shuffled():
    def key(index):
        return sha256(("tree-route-v1/"+str(index)).encode("ascii")).digest()
    return tuple(sorted(d.ORIGINAL,key=key))


def cost(weights,order):
    depth_at=profile(order)
    return sum(v*depth_at[i] for i,v in weights.items())


def random_order(weights):
    n=len(weights)
    check(n>=2)
    depths=[depth(i+1) for i in range(n)]
    mu=F(sum(depths),n)
    avg=F(sum(weights.values()),n)
    variance=sum((x-mu)**2 for x in depths)*sum((y-avg)**2 for y in weights.values())/(n-1)
    return dict(mean=str(mu*sum(weights.values())),variance=str(variance),std=sqrt(float(variance)))


def worst(savings,radius):
    """Minimize expected saving relative to the original tree in a TV ball around uniform."""
    check(savings and 0<=radius<=1)
    n=len(savings)
    probabilities=[F(1,n)]*n
    order=sorted(range(n),key=savings.__getitem__,reverse=True)
    low=order[-1]
    left=radius
    moved=F(0)
    donors=0
    for k in order:
        if left<=0 or savings[k]==savings[low]:
            break
        size=min(probabilities[k],left)
        left-=size
        donors+=1
        moved+=size
        probabilities[k]-=size
        probabilities[low]+=size
    check(sum(probabilities)==1 and min(probabilities)>=0)
    tv=sum(abs(p-F(1,n)) for p in probabilities)/2
    check(tv==moved and tv<=radius)
    value=sum(p*s for p,s in zip(probabilities,savings,strict=True))
    return value,dict(from_events=donors,moved=str(moved),to_event_cost=savings[low])


def threshold(savings,overhead):
    n=len(savings)
    low=min(savings)
    budget=F(sum(savings)-overhead)
    if budget<=0:
        return dict(status="nonpositive_at_start")
    if n*low>overhead:
        return dict(status="positive_throughout")
    for k,value in enumerate(sorted(savings,reverse=True)):
        drop=value-low
        if drop>=budget:
            check(drop>0)
            rho=(k+budget/drop)/n
            cost,proof=worst(savings,rho)
            check(cost*n==overhead)
            return dict(status="strictly_below",radius=str(rho),value=float(rho),witness=proof)
        budget-=drop
    raise ArithmeticError("missing crossing")


def drift(savings,cold,moves):
    charges={"edits_only":0,"remap":moves,"round":cold+moves}
    comparisons={}
    for radius in RADII:
        value,proof=worst(savings,radius)
        comparisons[str(radius)]=dict(minimum_saving=str(value),witness=proof,
               post_cost={k:str(value*len(savings)-v) for k,v in charges.items()})
    return dict(critical={k:threshold(savings,v) for k,v in charges.items()},
                fixed=charges,table=comparisons)
