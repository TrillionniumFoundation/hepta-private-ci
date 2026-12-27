"""Uniform pair and ordering laws and exact key occupancy."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
from math import lcm,prod
import numpy as np
from scipy.optimize import linear_sum_assignment
from ..direct_repeated.study import check


def joint(a,b,method):
    m,n = len(a),len(b)
    overlap = set(a)&set(b)
    check(len(set(a))==m and len(set(b))==n and min(m,n)>0,"sets")
    if method=="pair":
        common = F(1,max(m,n))
        total = 1-common*len(overlap)
        def mass(x,y):
            if x==y:
                return common
            return ((F(1,m)-common*int(x in overlap))*(F(1,n)-common*int(y in overlap))/total
                    if total else F(0))
    elif method=="rank":
        size = m+n-len(overlap)
        def mass(x,y):
            return F(1,size) if x==y else (F(int(x not in b),n)+F(int(y not in a),m))/size
    else:
        check(method=="independent","law")
        def mass(x,y):
            return F(1,m*n)
    out = {(x,y):mass(x,y) for x in a for y in b}
    for x in a:
        check(sum(out[x,y] for y in b)==F(1,m),"left marginal")
    for y in b:
        check(sum(out[x,y] for x in a)==F(1,n),"right marginal")
    return out


def sample(a,b,rng):
    weights = joint(a,b,"pair")
    scale = lcm(*(t.denominator for t in weights.values()))
    draw = rng.randrange(scale)
    for pair,p in weights.items():
        draw -= int(p*scale)
        if draw<0:
            return pair
    raise ValueError("grid")


def matching(keys,owners):
    left = [i for i in keys if owners[i]<4]
    right = [j for j in keys if owners[j]>=4]
    if not left or not right:
        return ()
    scale = lcm(*(len(v) for v in keys.values()))**2
    check(scale*(len(keys)+1)<2**52,"weight precision")
    weights = np.zeros((len(left),len(right)),dtype=np.int64)
    by_key = defaultdict(set)
    for b,j in enumerate(right):
        for x in keys[j]:
            by_key[x].add(b)
    for a,i in enumerate(left):
        m = len(keys[i])
        for x in keys[i]:
            for b in sorted(by_key[x]):
                n = len(keys[right[b]])
                weights[a,b] += (scale//max(m,n))-(scale//(m*n))
    u,v = linear_sum_assignment(weights,maximize=True)
    return tuple((left[a],right[b]) for a,b in zip(u,v) if weights[a,b])


def rank_use(sets):
    unique = set(map(frozenset,sets))
    trimmed = [v for v in unique if not any(w<v for w in unique)]
    check(trimmed and len(trimmed)<=22,"inclusion size")
    return sum(F((-1)**(t-1),len(frozenset.union(*part))) for t in range(1,len(trimmed)+1)
               for part in combinations(trimmed,t))


def occupancy(keys,pairs=(),rank=False):
    linked = {i:min(a,b) for a,b in pairs for i in (a,b)}
    groups = defaultdict(list)
    for i,row in keys.items():
        for x in row:
            groups[x].append(i)
    out,lower = {},F(0)
    for x,users in groups.items():
        largest = max(F(1,len(keys[i])) for i in users)
        lower += largest
        if rank:
            out[x] = rank_use([keys[i] for i in users])
        else:
            events = defaultdict(F)
            for i in users:
                group = linked.get(i,i)
                events[group] = max(events[group],F(1,len(keys[i])))
            out[x] = 1-prod((1-prob for prob in events.values()),start=F(1))
        check(largest<=out[x]<=1,"union")
    return out,lower
