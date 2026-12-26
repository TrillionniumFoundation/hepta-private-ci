"""Independent shape enumeration and one-budget dual line, using exact integer arithmetic."""

import itertools
from fractions import Fraction
from functools import lru_cache

from policy_tree import MENU


def independent(market, arm, q, scale):
    price = {}
    supported = {"early": "EZB", "bare": "ZB"}.get(arm, "ELZB")
    modes = (0,) if arm == "commit" else (0, 1)
    hazard = 0 if arm == "naive" else 1
    ok = 8 - hazard
    coeff = [w * (scale - 2 * v) for w, v in zip(market.weights, q, strict=True)]
    read_cost = [w * scale * (market.den // 16384) for w in market.weights]
    states = tuple(range(4))
    for mode in supported:
        values = market.pay[mode]

        @lru_cache(None)
        def deliver(path, z, failed, values=values):
            return max(
                sum(coeff[s] * values[failed][s][j] for s in z)
                for j, entry in enumerate(MENU)
                if entry.path == path and entry.cost + 2 * failed <= 8
            )

        def add(paths, score, mode=mode):
            size = max(
                17 + 17 * len(p) + 48 * int(mode == "E" or (mode == "L" and 2 in p))
                for p in paths
            )
            price[size] = max(score, price.get(size, score))

        add([()], 64 * deliver((), states, 0))
        if arm == "now":
            continue
        for first, observe in itertools.product((1, 2), modes):
            second = 3 - first
            if observe:
                cells = [
                    tuple(z for z in states if int(bool(z & first)) == b)
                    for b in (0, 1)
                ]
            else:
                cells = [states]
            for actions in itertools.product((-1, *modes), repeat=len(cells)):
                score = 8 * hazard * deliver(
                    (), states, first
                ) - 8 * ok * observe * sum(read_cost)
                paths = []
                for z, act in zip(cells, actions, strict=True):
                    if act == -1:
                        paths.append((first,))
                        score += 8 * ok * deliver((first,), z, 0)
                    else:
                        paths.append((first, second))
                        score += hazard * ok * deliver((first,), z, second)
                        if act:
                            for bit in (0, 1):
                                subset = tuple(
                                    s for s in z if int(bool(s & second)) == bit
                                )
                                score += ok * ok * deliver((first, second), subset, 0)
                            score -= ok * ok * sum(read_cost[i] for i in z)
                        else:
                            score += ok * ok * deliver((first, second), z, 0)
                add(paths, score)
        deliver.cache_clear()
    # Minimize the line envelope in the reservation price instead of forming primal pairs.
    slopes = {Fraction(0)}
    for i, j in itertools.combinations(price, 2):
        slope = Fraction(price[i] - price[j], i - j)
        if slope >= 0:
            slopes.add(slope)
    return min(
        (max(v + (51 - i) * slope for i, v in price.items()), slope) for slope in slopes
    )
