"""Exact post-deployment envelope for continuous protection weights.

Use only as a capacity diagnostic. Group-wise choices can use future outcomes.
"""
from collections import Counter
from fractions import Fraction
from itertools import combinations
import json

from coverage_compare import FIXED, check, join


def cuts(costs):
    points = {Fraction(0),Fraction(4)}
    for (t0,w0),(t1,w1) in combinations(costs.values(),2):
        d = t0-t1
        slope = 3*(w0-w1)-2*d
        if slope:
            v = Fraction(-8*d,slope)
            if 0<v<4:
                points.add(v)
    return points


def probes(points):
    grid = sorted(points)
    return points | {(x+y)/2 for x,y in zip(grid,grid[1:])}


def choose(costs,anchor,u):
    m,n = u.numerator,u.denominator
    def score(key):
        t,w = costs[key]
        return 2*(4*n-m)*t+3*m*w,key!=anchor
    return min(FIXED,key=score)


def reach(rows,anchors):
    best,counts,pp = 0,Counter(),[]
    for search,stats in rows:
        arms = set()
        for a in anchors:
            table = search["costs"][a]
            check([choose(table,a,u) for u in range(5)]==search["choices"][a])
            arms.update(choose(table,a,x) for x in probes(cuts(table)))
        pp.append([n for n in FIXED if n in arms])
        lowest = min(stats[n]["loss"] for n in arms)
        best += lowest
        for t in ("G","S","slow","flat"):
            counts[t] += int(lowest<stats[t]["loss"])
    return dict(floor=best,max_strict=counts,reachable=pp)


def paths(rows):
    # Split a common grid at every crossing and its integer translates.
    values = {Fraction(2)}
    for search,_ in rows[10:]:
        values |= cuts(search["costs"]["slow"])
    shifted = {v+j for v in values for j in range(-4,5) if 0<=v+j<=4}
    grid = sorted(probes(shifted))
    def options(w,us):
        out = []
        subset = rows[10*w:10*w+10]
        for v in us:
            selected = [stats[choose(search["costs"]["slow"],"slow",v)] for search,stats in subset]
            wins = {n:sum(x["loss"]<t[n]["loss"] for x,(_,t) in zip(selected,subset,strict=True))
                    for n in ("G","S")}
            out.append((v,sum(t["loss"] for t in selected),sum(t["hits"] for t in selected),wins))
        return out
    start, = options(0,[Fraction(2)])
    left = options(1,[u for u in grid if abs(u-2)<=1])
    right = options(2,grid)
    results = []
    for b in left:
        for c in right:
            if abs(b[0]-c[0])<=1:
                steps = [start,b,c]
                results.append(dict(u=[str(s[0]) for s in steps],loss=sum(s[1] for s in steps),
                                    hits=sum(s[2] for s in steps),
                                    wins={n:sum(s[3][n] for s in steps) for n in ("G","S")}))
    winner = min(results,key=lambda r:(r["loss"],-r["hits"]))
    return dict(points=len(grid),paths=len(results),best=winner,
                max_strict={n:max(s["wins"][n] for s in results) for n in ("G","S")},
                below_flat=sum(r["loss"]<sum(t["flat"]["loss"] for _,t in rows) for r in results))


def run():
    rows,_,_,_ = join()
    # A tie-only preferred candidate exists at the single crossing 1/2.
    demo = {name:(1,1) for name in FIXED}
    demo.update(slow=(0,0),mixed=(-3,14),flat=(3,-14))
    check(choose(demo,"slow",Fraction(1,2))=="slow")
    check([choose(demo,"slow",Fraction(i,4)) for i in (1,3)]==["mixed","flat"])
    return {"slow":reach(rows,["slow"]),"either":reach(rows,["slow","old"]),
            "continuous":paths(rows)}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
