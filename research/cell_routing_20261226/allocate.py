"""Allocate a fixed integer budget by additive or product dynamic programming."""
from collections import Counter
from functools import lru_cache
from itertools import product, permutations
from math import prod, factorial, lcm

from prefix import require


@lru_cache(None)
def feasible(n):
    require(type(n) is int and 0 <= n <= 5, "number of orders")
    return tuple(x for x in product(range(3),repeat=n) if sum(x) == n)


def values(rows, additive):
    den = [sum(r)+4 for r in rows]
    common = lcm(*den)
    result = []
    for r, b in zip(rows,den,strict=True):
        require(len(r) == 4 and all(type(x) is int and x >= 0 for x in r), "counts")
        # Product denominators are independent of the choice. Sums need a common unit.
        scale = common//b if additive else 1
        result.append(tuple((sum(r[:i+1])+i+1)*scale for i in range(3)))
    return result


def candidates(rows, additive=False):
    weights = values(rows, additive)
    n = len(rows)
    prior = {0:((0 if additive else 1, 0), [()])}
    for row in weights:
        stage = {}
        for spent, ((score,tie), paths) in prior.items():
            for x,w in enumerate(row):
                m = spent+x
                if m > n:
                    continue
                objective = (score+w if additive else score*w, tie-abs(x-1))
                if m not in stage or objective > stage[m][0]:
                    stage[m] = (objective, [])
                if objective == stage[m][0]:
                    stage[m][1].extend(p+(x,) for p in paths)
        prior = stage
    pair, paths = prior[n]
    def direct(x):
        s = [row[b] for row,b in zip(weights,x,strict=True)]
        return (sum(s) if additive else prod(s), -sum(abs(t-1) for t in x))
    scores = {x:direct(x) for x in feasible(n)}
    require(pair == max(scores.values()) and sorted(paths) == [x for x,s in scores.items() if s == pair],
            "dynamic vs exhaustive")
    return tuple(paths)


def distribution(tied, mode):
    n = len(tied[0])
    if mode == "source":
        return Counter({max(tied):1})
    if mode == "reverse":
        return Counter({max(tied,key=lambda v:v[::-1]):1})
    require(mode == "permuted", "order")
    if len(tied) == 1:
        return Counter({tied[0]:factorial(n)})
    return Counter(max(tied,key=lambda v:tuple(v[i] for i in order))
                   for order in permutations(range(n)))
