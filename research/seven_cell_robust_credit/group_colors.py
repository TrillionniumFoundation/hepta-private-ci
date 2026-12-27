"""Bounds on distinct rules for 24 strict wins under retrospective routing."""
from functools import cache
from itertools import combinations
import json

import numpy as np

from group_common import winning
from group_support import dot,points
from group_complete_review import expanded
from price_memory_review import check,load
from week_share_review import cases


def chromatic(target,edges):
    graph = {v:set() for v in target}
    for a,b in edges:
        if a in graph and b in graph:
            graph[a].add(b)
            graph[b].add(a)
    assigned = {}
    def attempt(k,used):
        if len(assigned)==len(target):
            return True
        missing = graph.keys()-assigned.keys()
        excluded = {v:{assigned[w] for w in graph[v] if w in assigned} for v in missing}
        v = max(missing,key=lambda q:(len(excluded[q]),len(graph[q]),q))
        for c in range(min(k,used+1)):
            if c not in excluded[v]:
                assigned[v] = c
                if attempt(k,max(used,c+1)):
                    return True
                del assigned[v]
        return False
    return next(k for k in range(1,len(graph)+1) if attempt(k,0))


def simplex(n):
    return np.asarray([(a,b,c,n-a-b-c) for a in range(n+1) for b in range(n-a+1)
                       for c in range(n-a-b+1)],dtype=np.int64)


def outcomes(groups,rows,options,n):
    grid = simplex(n)
    masks = np.zeros(len(grid),dtype=np.int64)
    extra = {w:0 for choices in options.values() for w,_,_ in choices}
    for i,(g,r) in enumerate(zip(groups,rows,strict=True)):
        order,values = points(g)
        check(0<=min(map(min,values))<=max(map(max,values))<(1<<63)//n)
        better = np.array([int(r[k][0]<r[order[0]][0]) for k in order],dtype=np.int64)
        ids = (grid@np.array(values,dtype=np.int64).T).argmin(axis=1)
        masks |= better[ids]<<i
        for w in extra:
            choice = min(range(len(order)),key=lambda j:dot(w,values[j]))
            extra[w] |= int(better[choice])<<i
    observed = set(map(int,np.unique(masks)))|set(extra.values())
    frontier = []
    for m in sorted(observed,key=lambda x:(-x.bit_count(),x)):
        if not any(m&v==m for v in frontier):
            frontier.append(m)
    check(sum(1<<i for i in options)==int(np.bitwise_or.reduce(frontier)))
    return frontier,len(grid),len(observed)


def cover(frontier):
    indexed = {i:[m for m in frontier if m&(1<<i)] for i in range(30)}
    @cache
    def solve(pending):
        if not pending:
            return 0
        first = min((i for i in indexed if pending&(1<<i)),key=lambda i:len(indexed[i]))
        return 1+min(solve(pending&~m) for m in indexed[first])
    return solve


def summary(label,n):
    ref = load("group_common.json")[label]
    groups,_ = expanded(label)
    rows,_ = cases(label)
    options = winning(groups,rows)
    check(list(options)==ref["possible"])
    masks,count,distinct = outcomes(groups,rows,options,n)
    solve = cover(masks)
    bounds = []
    for target in combinations(options,24):
        lo = chromatic(target,ref["edges"])
        hi = solve(sum(1<<v for v in target))
        check(lo<=hi)
        bounds.append([lo,hi])
    best = max(m.bit_count() for m in masks)
    check(best<=ref["common_upper"])
    return dict(weights=count,denominator=n,masks=distinct,maximal=len(masks),best_seen=best,
                lower=min(t[0] for t in bounds),upper=min(t[1] for t in bounds),subsets=bounds)


if __name__=="__main__":
    check(chromatic(range(5),[(i,(i+1)%5) for i in range(5)])==3)
    check(chromatic(range(5),[(0,1),(1,2),(2,3),(3,0)])==2)
    check(cover([3,5,6])(7)==2)
    print(json.dumps({k:summary(k,64) for k in ("retention","coverage")},sort_keys=True,indent=2))
