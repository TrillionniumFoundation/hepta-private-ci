"""Post-hoc sensitivity: all equal-mean worst masks, without any new SDK observation."""
from collections import Counter
from fractions import Fraction as Q
from math import comb
import json

from ..option.planner import primary
from .contract import population
from .routing import K, WIDTH, bands, waiting


def count_ties(base, increments, needed):
    paths = [Counter() for _ in range(needed+1)]
    paths[0][tuple(base)] = 1
    for i, add in enumerate(increments):
        for k in range(min(i+1, needed), 0, -1):
            for vector, n in paths[k-1].items():
                out = tuple(x+y for x, y in zip(vector, add, strict=True))
                paths[k][out] += n
    return paths[needed]


def analyze():
    roster, rates = population(primary())
    intervals = bands(rates)
    boundary = sorted(Q(w, r) for r, _, w in roster.values())[K-1]
    counts = Counter()
    constant = [0]*len(intervals)
    increments = []
    below = 0
    for r, a, w in roster.values():
        value = Q(w, r)
        below += int(value < boundary)
        add = []
        for j, (lo, _) in enumerate(intervals):
            flag = waiting(lo, r)
            constant[j] += w*int(value < boundary) if flag else a
            add.append(w*int(flag))
        if value == boundary:
            increments.append(tuple(add))
    profiles = count_ties(constant, increments, K-below)
    total = sum(profiles.values())
    if total != comb(len(increments), K-below):
        raise ValueError("incomplete tie assignment count")
    charged = sum(a for _, a, _ in roster.values())
    means = set()
    for vector, n in profiles.items():
        mass = Counter()
        for score, (lo, hi) in zip(vector, intervals, strict=True):
            mass[(score > charged)-(score < charged)] += hi-lo
        counts[mass[1], mass[0], mass[-1]] += n
        means.add(sum(Q(x*(hi-lo), WIDTH) for x, (lo, hi) in zip(vector, intervals, strict=True)))
    if len(means) != 1:
        raise ValueError("fixed expectation depends on tie order")
    status = [dict(better=str(Q(a, WIDTH)), equal=str(Q(b, WIDTH)),
                   worse=str(Q(c, WIDTH)), masks=n) for (a, b, c), n in sorted(counts.items())]
    return dict(masks=total, profiles=len(profiles), mean=str(means.pop()), probabilities=status)


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
