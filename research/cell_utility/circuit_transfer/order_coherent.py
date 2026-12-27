"""Exact conflict reduction for deterministic state and fixed-priority orders."""
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import sys

import order_ceiling as oc
import order_telecom as t
from order_repeat import check,steps


def masks(bits):
    while bits:
        p = bits&-bits
        yield p
        bits ^= p


def fast(test,kind):
    if kind=="full":
        return oc.bound(test,kind)
    hist = Counter(test)
    unique = sorted(hist)
    choice = (1<<len(unique))-1
    graphs = oc.constraints(unique,kind)
    if kind=="transition":
        # A single order may itself imply a cycle of preferences.
        def valid(mask):
            return not any(oc.cycle(g,mask) for g in graphs.values())
        choice = sum(v for v in masks(choice) if valid(v))
        links = {p:0 for p in masks(choice)}
        for p in masks(choice):
            for q in masks(choice&(p-1)):
                if not valid(p|q):
                    links[p] |= q
                    links[q] |= p
    else:
        actions = defaultdict(Counter)
        for i,s in enumerate(unique):
            for q,p,a in steps(s):
                actions[oc.context(q,p,kind)][a] |= 1<<i
        links = {p:0 for p in masks(choice)}
        for state,options in actions.items():
            for group in options.values():
                for p in masks(group):
                    links[p] |= sum(options.values())^group

    weight = {1<<i:hist[s] for i,s in enumerate(unique)}

    @lru_cache(None)
    def solve(mask):
        if not mask:
            return 0,0
        p = max(masks(mask),key=lambda v:(links[v]&mask).bit_count())
        if not links[p]&mask:
            if kind=="transition":
                for graph in graphs.values():
                    bad = oc.cycle(graph,mask)
                    if bad:
                        return max(solve(mask&~v) for v in dict.fromkeys(bad))
            return sum(weight[v] for v in masks(mask)),mask
        if kind!="transition":
            # Only binary conflicts here. Disconnected components can be solved separately.
            component = frontier = p
            while frontier:
                new = 0
                for v in masks(frontier):
                    new |= links[v]
                frontier = new&mask&~component
                component |= frontier
            if component!=mask:
                a,l = solve(component)
                b,r = solve(mask^component)
                return a+b,l|r
            val,bits = solve(mask&~(p|links[p]))
            return max((val+weight[p],bits|p),solve(mask^p))
        # Including p may still trigger a cycle of length >=3, so retain p in this branch.
        return max(solve(mask&~links[p]),solve(mask^p))

    value,bits = solve(choice)
    kept = [unique[k.bit_length()-1] for k in masks(bits)]
    oc.witness(kept,kind)
    check(sum(hist[s] for s in kept)==value)
    return [value,solve.cache_info().currsize]


def bounds(test):
    out = {k:fast(test,k) for k in oc.MODES}
    a,b,c,d = [out[k][0] for k in oc.MODES]
    check(len(test)>=a>=b>=max(c,d))
    return dict(bounds=out,cases=len(test),unique=len(set(test)))


def detail(folder):
    split,_ = t.groups(folder)
    return {k:bounds(y) for k,(_,h,y) in split.items()}


if __name__=="__main__":
    print(t.wire(detail(Path(sys.argv[1]))),end="")
