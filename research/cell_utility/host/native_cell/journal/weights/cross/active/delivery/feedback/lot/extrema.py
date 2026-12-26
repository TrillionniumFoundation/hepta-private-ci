"""Finite sensitivity to arbitrary fixed availability. Do not retune the policy."""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import accumulate
from math import comb, prod
import json

from ..option.planner import primary
from .contract import population
from .routing import K, WIDTH


def compositions(n, sizes):
    if len(sizes) == 1:
        if 0 <= n <= sizes[0]:
            yield (n,)
        return
    for i in range(min(n, sizes[0])+1):
        for tail in compositions(n-i, sizes[1:]):
            yield (i, *tail)


def limits(rows, active):
    by_rate = defaultdict(list)
    paid = 0
    for r, a, w in rows:
        if WIDTH % r:
            raise ValueError("undefined probability")
        by_rate[r].append(w)
        paid += a
    rates = sorted(by_rate)
    sizes = [len(by_rate[r]) for r in rates]
    draws = Counter(sum(int(ticket*r < WIDTH) for r in rates) for ticket in range(WIDTH))
    totals = {j: sum(w if rates.index(r) < j else a for r, a, w in rows) for j in draws}
    tails = [[list(accumulate(sorted(by_rate[r], reverse=sign), initial=0))
              for r in rates] for sign in (True, False)]
    represented = patterns = 0
    wins, losses = [], []
    for cuts in compositions(len(rows)-active, sizes):
        represented += prod(comb(n, k) for n, k in zip(sizes, cuts, strict=True))
        patterns += 1
        for table in tails:
            removed = list(accumulate((array[k] for array, k in zip(table, cuts, strict=True)),
                                      initial=0))
            wins.append(sum(m for j, m in draws.items() if totals[j]-removed[j] > paid))
            losses.append(sum(m for j, m in draws.items() if totals[j]-removed[j] < paid))
    if represented != comb(len(rows), active):
        raise ValueError("missing count vectors")
    return dict(active=active, masks=represented, patterns=patterns,
                win_low=str(Q(min(wins), WIDTH)), win_high=str(Q(max(wins), WIDTH)),
                loss_low=str(Q(min(losses), WIDTH)), loss_high=str(Q(max(losses), WIDTH)))


def analyze():
    roster, _ = population(primary())
    rows = tuple(roster.values())
    return [limits(rows, k) for k in range(K, len(rows)+1)]


if __name__ == "__main__":
    print(json.dumps(analyze(), sort_keys=True, separators=(",", ":")))
