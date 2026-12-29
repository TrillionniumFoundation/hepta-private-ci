"""Independent finite enumeration. Every witness follows its own two exact counters."""
import itertools as it
import json
from envelope import extrema, Infeasible


def check(ok):
    if not ok:
        raise AssertionError


def exhaustive(n, step, cuts):
    k = n+len(cuts)
    barriers = [t+1+j for j,t in enumerate(cuts)]
    visible = [j for j in range(k) if j not in barriers]
    by_obs = {}
    for first in it.combinations_with_replacement(range(2*step), k):
        for second in it.combinations_with_replacement(range(2*step), k):
            totals = [a+b for a,b in zip(first,second,strict=True)]
            live = tuple(totals[i] for i in barriers)
            obs = tuple(tuple(path[i]//step for i in visible) for path in (first,second))
            key = obs,live
            rel = [0]+[totals[i] for i in visible]
            by_obs.setdefault(key,set()).add(tuple(y-x for x,y in it.pairwise(rel)))
    tests = 0
    for (paths,live), options in by_obs.items():
        for flags in it.product((0,1), repeat=n):
            result = extrema(paths, flags, cuts, live, step)
            def expected(match):
                values = [sum(q for q,b in zip(seq, flags, strict=True) if b==match)
                          for seq in options]
                return min(values),max(values)
            if result != expected(1)+expected(0):
                raise AssertionError((paths, flags, cuts, live, step, result, expected(1)+expected(0)))
            tests += 1
    return dict(n=n, tick=step, cuts=cuts, observations=len(by_obs), verified=tests)


def negative():
    rows = [
        ([[1,1],[0,0]], [0], [1]),
        ([[0,0],[0,0]], [0], [3]),
        ([[0,1,1],[0,0,0]], [0,1], [3,2]),
        ([[0,0,0,0],[0,1,1,1]], [0,2], [4,2]),
        ([[0,0,0],[0,1,1]], [0,0], [1,1]),
        ([[0,0,0],[1,0,0]], [0,1], [1,1]),
        ([[0,0,0,1],[0,0,0,1]], [0,3], [0,4]),
    ]
    count = 0
    for paths,cuts,live in rows:
        try:
            extrema(paths, [True]*len(paths[0]), cuts, live, 2)
        except Infeasible:
            count += 1
    check(count==len(rows))
    return count


if __name__ == "__main__":
    tables = [exhaustive(*p) for p in ((3,2,()), (3,3,(1,)), (3,2,(0,1)), (4,2,(0,1,2)))]
    print(json.dumps(dict(exhaustive=tables, negatives=negative(), measured_batches=0),
                     indent=2,sort_keys=True))
