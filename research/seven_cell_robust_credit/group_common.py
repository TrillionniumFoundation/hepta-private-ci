"""Prove joint restrictions with conflicts among groups that can win separately."""
from functools import cache
from itertools import combinations
import json

from group_support import AXES,certificate,dot,normal,points
from group_complete_review import expanded
from price_memory_review import check
from week_share_review import cases


def winning(groups,rows):
    possible = {}
    for i,(group,row) in enumerate(zip(groups,rows,strict=True)):
        order,data = points(group)
        options = []
        for j,key in enumerate(order):
            if row[key][0]>=row[order[0]][0]:
                continue
            witness = certificate(data,j)
            if witness is None:
                continue
            gaps = [tuple(a-b for a,b in zip(v,data[j],strict=True))
                    for h,v in enumerate(data) if h!=j]
            options.append((witness,gaps[:j],gaps[j:]))
        if options:
            possible[i] = options
    return possible


def ok(v,strict,weak):
    return all(dot(v,t)>0 for t in strict) and all(dot(v,t)>=0 for t in weak)


def coexist(a,b):
    s = a[1]+b[1]
    w = a[2]+b[2]
    if ok(a[0],s,w) or ok(b[0],s,w):
        return True
    # A pair of strictly positive inequalities cannot sum to a nonpositive one.
    if any(max(u+v for u,v in zip(x,y,strict=True))<=0 for x in a[1] for y in b[1]):
        return False
    planes = list(dict.fromkeys(v for v in s+w if min(v)<0))
    acc = [0]*4
    for x,y,z in combinations([*AXES,*planes],3):
        v = normal(x,y,z)
        if max(v)<=0:
            v = tuple(-t for t in v)
        if min(v)<0 or not any(v) or any(dot(v,r)<0 for r in planes):
            continue
        for j,t in enumerate(v):
            acc[j] += t
        if ok(acc,s,w):
            return True
    return False


def upper(indices,edges):
    conflict = {i:set() for i in indices}
    for i,j in edges:
        if i in conflict and j in conflict:
            conflict[i].add(j)
            conflict[j].add(i)
    @cache
    def solve(rest):
        if not rest:
            return 0
        i = max(rest,key=lambda x:len(conflict[x]&rest))
        if not conflict[i]&rest:
            return len(rest)
        return max(solve(rest-{i}),1+solve(rest-{i}-conflict[i]))
    return solve(frozenset(indices))


def review(label):
    groups,_ = expanded(label)
    rows,_ = cases(label)
    options = winning(groups,rows)
    edges = []
    for i,j in combinations(options,2):
        if not any(coexist(a,b) for a in options[i] for b in options[j]):
            edges.append([i,j])
    phase = [upper([g for g in options if g//10==w],edges) for w in range(3)]
    common = upper(options,edges)
    check(common<=sum(phase)<=len(options))
    return dict(possible=list(options),edges=edges,common_upper=common,phase_upper=phase)


if __name__=="__main__":
    print(json.dumps({k:review(k) for k in ("retention","coverage")},sort_keys=True,indent=2))
