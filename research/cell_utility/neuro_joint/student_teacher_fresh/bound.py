"""A compatible pair is uniformly placed. Neither possible hidden choice changes any observation."""
from fractions import Fraction as F
from itertools import permutations

from .generator import check

COST = F(1,50)
HALF = F(1,2)


def optimum(remaining,compatible,cap):
    finish = HALF if compatible<2 else F(0)
    if not cap:
        return finish
    hit = F(compatible,remaining)
    value = -COST
    if hit:
        value += hit*optimum(remaining-1,compatible-1,cap-1)
    if hit<1:
        value += (1-hit)*optimum(remaining-1,compatible,cap-1)
    return max(finish,value)


def enumerate_paths(cap):
    states = list(permutations(range(4)))
    first = [min(p.index(0),p.index(1))+1 for p in states]
    hits = F(sum(j<=cap for j in first),2*len(states))
    calls = F(sum(min(j,cap) for j in first),len(states))
    value = hits-COST*calls
    check(value==optimum(4,2,cap))
    return dict(hit=str(hits),reads=str(calls),net=str(value),permutations=len(states))


def proof():
    return {str(i):enumerate_paths(i) for i in (1,2,3)}
