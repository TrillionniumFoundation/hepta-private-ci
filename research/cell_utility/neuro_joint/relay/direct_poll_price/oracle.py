"""Literal independent subsets and binary replies with or without ties."""
from fractions import Fraction as F
from itertools import product
from ..direct_tick_fold.codec import pack


def levels(row,i,gap):
    p,m,s,d = row
    weights = (1,)*s+(2,)*d
    values = set()
    for z in product((-1,0,1),repeat=len(weights)):
        ready = [(j,y) for j,y in enumerate(z) if y>=0]
        score = F(p+sum(weights[j]*y for j,y in ready),m+sum(weights[j] for j,y in ready))
        q = 1+int(gap>=70)+len(pack(s+d,ready,True))
        values.add(((score,-i),q))
    return sorted(values)


def literal(inputs,gaps,policy=None):
    n = len(inputs)
    ids = tuple(range(n))
    replies = [levels(row,i,gaps[i]) for i,row in enumerate(inputs)]
    lo,hi = [min(r)[0] for r in replies],[max(r)[0] for r in replies]
    worlds = list(product(*replies))
    pending = tuple(i for i,row in enumerate(inputs) if sum(row[2:]))
    masks = [sum((1<<i)*int(v) for i,v in zip(pending,z,strict=True))
             for z in product((0,1),repeat=len(pending))]

    def cost(w,mask):
        low = [w[i][0] if mask>>i&1 else lo[i] for i in ids]
        h = [w[i][0] if mask>>i&1 else hi[i] for i in ids]
        winner = -max(low)[1]
        if any(i!=winner and h[i]>low[winner] for i in ids):
            return None
        return 1+int(gaps[winner]>=70 and not mask>>winner&1)+sum(w[i][1] for i in ids if mask>>i&1)

    ref = [min(value for mask in masks if (value:=cost(w,mask)) is not None) for w in worlds]
    memo = {}

    def walk(mask,subset):
        if (mask,subset) in memo:
            return memo[mask,subset]
        world = worlds[subset[0]]
        charge = cost(world,mask)
        if charge is not None:
            return max(charge-ref[k] for k in subset)
        candidates = [i for i in pending if not mask>>i&1]
        if policy:
            t = policy["center"]
            rivals = policy["then"]
            take_upper = (policy["upper"]<=policy["rivals"] or
                          any(mask>>i&1 and world[i][0]>lo[t] for i in pending) or
                          any(not mask>>i&1 and i in policy["first"] for i in pending))
            if take_upper:
                candidates = [max(candidates,key=hi.__getitem__)]
            else:
                candidates = [next(i for i in rivals if i in candidates)]
        options = []
        for i in candidates:
            groups = {}
            for k in subset:
                groups.setdefault(worlds[k][i],[]).append(k)
            options.append(max(walk(mask|1<<i,tuple(keys)) for keys in groups.values()))
        memo[mask,subset] = answer = min(options)
        return answer
    return walk(0,tuple(range(len(worlds))))
