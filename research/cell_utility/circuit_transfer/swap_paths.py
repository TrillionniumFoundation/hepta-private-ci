"""Exhaustive check of four agents allowing arbitrary ties among three potential partners."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json

from swap_fit import V,GRAPHS,possible,check


def ranks(i):
    for order in product(range(3),repeat=3):
        if set(order)==set(range(max(order)+1)):
            yield order[:i]+(-1,)+order[i:]


def better(pay,a,b):
    delta = [pay[i][b[i]]-pay[i][a[i]] for i in V]
    return min(delta)>=0 and max(delta)>0


def paths(pay):
    candidates = {g:tuple(possible(pay,g)) for g in GRAPHS}

    @lru_cache(None)
    def walk(g,longest):
        nxt = candidates[g] if longest else candidates[g][:1]
        tail = max((walk(k,longest) for k in nxt),key=len,default=())
        return (g,)+tail

    rows = [(walk(g,False),walk(g,True)) for g in GRAPHS]
    blocked = []
    for g in GRAPHS:
        if candidates[g]:
            continue
        other = next((b for b in GRAPHS if better(pay,g,b)),None)
        blocked.append((g,other))
    return rows,blocked


def run():
    histogram = [Counter(),Counter()]
    maxima = [None,None]
    cases,stable,stuck = 0,0,0
    witness = None
    for pay in product(*(tuple(ranks(i)) for i in V)):
        cases += 1
        routes,endpoints = paths(pay)
        for group in routes:
            for j,seq in enumerate(group):
                histogram[j][len(seq)-1] += 1
                if maxima[j] is None or len(seq)>len(maxima[j][1]):
                    maxima[j] = pay,seq
        stable += len(endpoints)
        for g,b in endpoints:
            if b is not None:
                stuck += 1
                if not witness:
                    witness = pay,g,b
    check(cases==13**4 and all(sum(v.values())==cases*9 for v in histogram),"coverage")
    return dict(profiles=cases,cases=cases*9,stable=stable,dominated=stuck,witness=witness,
                lengths=histogram,longest=maxima,empirical=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
