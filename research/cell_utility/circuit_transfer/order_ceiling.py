"""Exact finite-test ceilings for deterministic ordering, including cyclic priorities."""
from collections import Counter,defaultdict
from functools import lru_cache
import json
from pathlib import Path
import sys

from order_repeat import NAMES,check,steps,source,ask,remove

MODES = ("full","conditional","remaining","transition")


def context(q,previous,kind):
    if kind=="conditional":
        return q,previous
    if kind=="remaining":
        return q
    check(kind=="transition")
    return previous


def constraints(unique,kind):
    out = defaultdict(Counter)
    for i,seq in enumerate(unique):
        for q,p,a in steps(seq):
            state = context(q,p,kind)
            for b in q:
                if b!=a:
                    out[state][a,b] |= 1<<i
    return out


def cycle(edges,mask):
    # Return a directed cycle, with all paths supporting each edge.
    graph = defaultdict(dict)
    for (a,b),who in edges.items():
        if who&mask:
            graph[a][b] = who&mask
    chain,seen = [],set()
    def visit(x):
        if x in chain:
            path = chain[chain.index(x):]+[x]
            return tuple(graph[a][b] for a,b in zip(path,path[1:]))
        if x not in seen:
            seen.add(x)
            chain.append(x)
            for y in graph[x]:
                conflict = visit(y)
                if conflict:
                    return conflict
            chain.pop()
    for k in list(graph):
        result = visit(k)
        if result:
            return result


def witness(bank,kind):
    # Construct independent topological orders using predecessor deletion.
    rules = defaultdict(lambda:defaultdict(set))
    for seq in bank:
        for q,p,a in steps(seq):
            pred = rules[context(q,p,kind)]
            for b in q:
                pred[b].update({a} if a!=b else set())
    order = {}
    for key,pred in rules.items():
        chosen = []
        while len(chosen)<len(pred):
            free = [j for j in pred if j not in chosen and pred[j].issubset(chosen)]
            check(free)
            chosen.append(min(free))
        order[key] = chosen
    for seq in bank:
        q,p = ask(seq),-1
        for target in seq:
            pick = next(x for x in order[context(q,p,kind)] if x in q)
            check(pick==target)
            q,p = remove(q,pick),pick


def bound(test,kind):
    hist = Counter(test)
    unique = sorted(hist)
    if kind=="full":
        groups = defaultdict(list)
        for seq,n in hist.items():
            groups[ask(seq)].append(n)
        return [sum(map(max,groups.values())),len(groups)]
    weights = [hist[s] for s in unique]
    all_bits = (1<<len(unique))-1
    graphs = [g for g in constraints(unique,kind).values() if cycle(g,all_bits)]

    @lru_cache(None)
    def solve(mask):
        for graph in graphs:
            bad = cycle(graph,mask)
            if bad:
                # At least one of these relations must disappear completely.
                return max(solve(mask&~v) for v in dict.fromkeys(bad))
        return sum(n for i,n in enumerate(weights) if mask&(1<<i)),mask

    value,keep = solve(all_bits)
    selected = [s for i,s in enumerate(unique) if keep&(1<<i)]
    witness(selected,kind)
    check(sum(hist[s] for s in selected)==value)
    return [value,solve.cache_info().currsize]


def all_limits(test):
    rows = {k:bound(test,k) for k in MODES}
    a,b,c,d = [rows[k][0] for k in MODES]
    check(len(test)>=a>=b>=max(c,d))
    return dict(bounds=rows,cases=len(test),unique=len(set(test)))


def review(folder):
    results = {}
    for domain in ("airline","retail"):
        _,tests,_ = source(folder,domain)
        for name,test in zip(NAMES,tests,strict=True):
            results[domain+"/"+name] = all_limits(test)
    return results


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
