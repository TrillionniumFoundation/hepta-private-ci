"""Deterministic feasible sets and primal/dual bounds for every randomized histogram gate."""
from dataclasses import dataclass
from fractions import Fraction as Q
from functools import cmp_to_key
from itertools import groupby
from operator import itemgetter


def check(ok):
    if not ok:
        raise ArithmeticError("invalid panel decision")


@dataclass
class Cut:
    weight: Q
    pivot: int
    partial: Q
    fractional: tuple
    selected: tuple
    detected: int

    @property
    def slope(self):
        return self.fractional[1]-self.fractional[2]


def order(power,cost):
    # CPython integer ratios give a fast ordering proposal. Resolve ties exactly.
    # The final independent dual bound never assumes any order is correct.
    def exact(i,j):
        d=power[j]*cost[i]-power[i]*cost[j]
        return (d>0)-(d<0) or i-j
    groups=sorted(((a/b,i) for i,(a,b) in enumerate(zip(power,cost,strict=True))),
                  key=itemgetter(0),reverse=True)
    for _,items in groupby(groups,itemgetter(0)):
        tied=[i for _,i in items]
        if len(tied)>1:
            tied.sort(key=cmp_to_key(exact))
        yield from tied


def candidate(power,first,second,weight,cap):
    left,all_=weight.numerator,weight.denominator
    right=all_-left
    check(0<=left<=all_ and 0<cap<sum(first)==sum(second)==sum(power))
    mixed=[left*i+right*j for i,j in zip(first,second,strict=True)]
    check(min(mixed)>0)
    running=0
    a=b=c=accepted=0
    chosen=[]
    budget=all_*cap
    for j in order(power,mixed):
        if running+mixed[j]>budget:
            fraction=Q(budget-running,mixed[j])
            check(0<=fraction<1)
            triple=(a+fraction*power[j],b+fraction*first[j],c+fraction*second[j])
            check(left*triple[1]+right*triple[2]==budget)
            return Cut(weight,j,fraction,triple,tuple(chosen),accepted)
        running+=mixed[j]
        a+=power[j]
        b+=first[j]
        c+=second[j]
        if max(b,c)<=cap:
            chosen.append(j)
            accepted=a
    raise ArithmeticError("unsaturated panel budget")


def dual(power,first,second,cut,level):
    # Exact support function over 0 <= r_j <= 1. Works for any positive pivot.
    a,n=cut.weight.numerator,cut.weight.denominator
    b=n-a
    index=cut.pivot
    p=power[index]
    q=a*first[index]+b*second[index]
    total=sum(power)
    slack=sum(max(0,w*q-p*(a*i+b*j)) for w,i,j in zip(power,first,second,strict=True))
    return min(Q(1),level*Q(n*p,q)+Q(slack,q*total))


def feasible(triple,cap):
    a,b,c=triple
    check(min(a,b,c)>=0)
    scale=Q(cap,max(b,c)) if max(b,c)>cap else Q(1)
    check(max(b,c)*scale<=cap)
    return a*scale


def bounds(power,first,second,alpha,epsilon,rounds=15):
    total=sum(power)
    check(0<=epsilon<alpha<1-epsilon and min(first)>0 and min(second)>0 and min(power)>=0)
    cap=int(total*(alpha-epsilon))
    candidates={}
    def at(weight):
        if weight not in candidates:
            candidates[weight]=candidate(power,first,second,weight,cap)
        return candidates[weight]
    equal=at(Q(1,2))
    small,large=at(Q(0)),at(Q(1))
    if small.slope>0 and large.slope<0:
        for _ in range(rounds):
            center=at((small.weight+large.weight)/2)
            if center.slope>=0:
                small=center
            else:
                large=center
    deterministic=max(candidates.values(),key=lambda z:z.detected)
    # Every relaxed candidate can be thinned uniformly to make both costs feasible.
    lower=max(feasible(v.fractional,cap) for v in candidates.values())
    pair=None
    if small.slope>0 and large.slope<0:
        ratio=-large.slope/(small.slope-large.slope)
        triple=tuple(ratio*i+(1-ratio)*j for i,j in zip(small.fractional,large.fractional,strict=True))
        check(0<=ratio<=1 and triple[1]==triple[2])
        lower=max(lower,feasible(triple,cap))
        pair=(small.weight,large.weight)
    lower=max(lower,deterministic.detected)
    # Cheapest Lagrangian bound at the original candidate budget as a proposal.
    # Re-evaluate all positive parts for the enlarged true-law budget.
    proposal=min(candidates.values(),key=lambda v:v.fractional[0])
    upper=min(Q(1),dual(power,first,second,proposal,alpha+epsilon)+epsilon)
    target=max(Q(0),Q(lower,total)-epsilon)
    check(Q(deterministic.detected,total)-epsilon<=upper and target<=upper)
    robust=tuple(i for i,(a,b,c) in enumerate(zip(power,first,second,strict=True))
                 if max(b,c)*total<=a*cap)
    return dict(deterministic=deterministic,equal=equal,robust=robust,
                dual=proposal,lower=target,upper=upper,bracket=pair,iterations=len(candidates),cap=cap)
