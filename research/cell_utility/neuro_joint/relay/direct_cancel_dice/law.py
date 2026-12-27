"""Finite uniform schedules and a minimax bound independent of the labels."""
from fractions import Fraction as F
from math import comb,lcm
from ..direct_cancel_read.task import digest
from ..direct_repeated.study import check


WIDTH = lcm(1,2,3,4)
ORDERS = ("source","sorted","hashed")


def slots(keys,rule):
    check(rule in ORDERS,"rule")
    n = len(keys)
    check(1<=n<=4 and len(set(keys))==n,"keys")
    if rule=="hashed":
        keys = sorted(keys,key=lambda x:(digest("slot-order-v1/"+"/".join(x)),x))
    elif rule=="sorted":
        keys = sorted(keys)
    return tuple(x for x in keys for _ in range(WIDTH//n))


def upper(N,m,n):
    check(1<=m and 1<=n and m+n-1<=N,"sizes")
    # Upper for one-key overlap, also cap by exact informed two-row coupling.
    numerator = sum(comb(i,m-1)*comb(i,n-1) for i in range(N))
    denominator = N*comb(N-1,m-1)*comb(N-m,n-1)
    return min(F(numerator,denominator),F(1,max(m,n)))


def state_bound(states):
    check(states>0 and states%2==0,"even")
    return 1 << (comb(states,states//2)//2)


def examples():
    results = {}
    for m,n in ((2,2),(2,3),(2,4),(3,4),(4,4)):
        results[f"{m}/{n}"] = dict(rank=str(F(1,m+n-1)),informed=str(F(1,max(m,n))),
                                    finite={str(N):str(upper(N,m,n)) for N in (16,64,256,1024,4096)})
    return dict(width=WIDTH,positive_ceiling=str(state_bound(WIDTH)),pairs=results)
