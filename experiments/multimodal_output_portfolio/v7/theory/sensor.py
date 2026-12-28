"""Exact interval bounds for a continuous sensor and a finite stopping policy.

Run beside check_theory.py. All choices and bounds use rational arithmetic.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from check_theory import frontier, pairs


TARGET = F(9, 32)
PAY = F(1, 128)
RATES = [F(k, 4) for k in (1, 2, 3, 4, 5, 6, 7, 8, 10, 12)]


def points(left, right, mode, rate, witness=False):
    """Relax posterior and transition probabilities independently by interval.

    A singleton interval gives a feasible frontier. Witness mode instead
    rebuilds every policy on one actual sensor, with no frontier pruning.
    """
    discount = 1 - PAY - rate * (left - F(1, 2))**2
    assert 0 < discount <= 1 and mode in ("fixed", "adaptive")
    assert left <= right and (not witness or left == right)

    @lru_cache(None)
    def history(diff, steps):
        rows = {}
        transitions = set()
        for s in {left, right}:
            odds = (s / (1 - s))**diff
            p = odds / (1 + odds)
            transitions.add((1 - s) + (2 * s - 1) * p)
            if mode == "adaptive" or steps == 0:
                rows[(F(0), (1 + p) / 2)] = "0"
                rows[(F(1), 1 - p / 2)] = "1"
        if steps:
            a = history(diff - 1, steps - 1)
            b = history(diff + 1, steps - 1)
            choices = product(a, b) if witness else pairs(a, b, True)
            for lhs, rhs in choices:
                y0, x0 = lhs
                y1, x1 = rhs
                for q in transitions:
                    y = (1 - q) * y0 + q * y1
                    m = (1 - q) * x0 + q * x1
                    x = m / (PAY * m + discount)
                    rows[(y, x)] = (a[lhs], b[rhs]) if witness else None
        return rows if witness else frontier(rows)

    if mode == "adaptive":
        return history(0, 3)
    if witness:
        return {pt: plan for n in range(4) for pt, plan in history(0, n).items()}
    return frontier(row for n in range(4) for row in history(0, n))


def optimize(mode, rate, tol=F(1, 10000)):
    a, b = F(1, 2), F(7, 8)
    grid = {s: points(s, s, mode, rate) for s in (a, b, F(5, 8))}
    cells = {(a, b): points(a, b, mode, rate)}
    for _ in range(30):
        hull = frontier(row for rows in grid.values() for row in rows)
        # Under the tested profiles the upper calibration boundary is active.
        (u, v), (y, x) = next((i, j) for i, j in zip(hull, hull[1:])
                               if i[0] <= TARGET < j[0])
        price = (v - x) / (y - u)
        weight = (TARGET - u) / (y - u)
        assert price >= 0 and 0 <= weight <= 1
        assert (1 - weight) * u + weight * y == TARGET
        upper = (1 - weight) * v + weight * x
        bounds = {cell: min(l + price * (q - TARGET) for q, l in rows)
                  for cell, rows in cells.items()}
        lower = min(bounds.values())
        assert 0 < lower <= upper
        if upper - lower <= tol:
            plans = []
            for point in [(u, v), (y, x)]:
                s = next(s for s, rows in grid.items() if point in rows)
                raw = points(s, s, mode, rate, witness=True)
                assert frontier(raw) == grid[s]
                plans.append((str(s), raw[point]))
            print("rate", rate, "mode", mode, "cells", len(cells),
                  "cost_bounds", float(lower), float(upper),
                  "right_weight", weight, "policies", plans)
            return lower, upper
        for (l, r), bound in bounds.items():
            if upper - bound <= tol:
                continue
            del cells[(l, r)]
            m = (l + r) / 2
            grid[m] = points(m, m, mode, rate)
            for lo, hi in [(l, m), (m, r)]:
                cells[(lo, hi)] = points(lo, hi, mode, rate)
    raise ArithmeticError("Interval gap did not close")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled.")
    for k in RATES:
        for schedule in ("fixed", "adaptive"):
            assert points(F(1, 2), F(1, 2), schedule, k) == [(0, F(3, 4))]
        lower_fixed, upper_fixed = optimize("fixed", k)
        lower_live, upper_live = optimize("adaptive", k)
        gap = 1 / upper_live - 1 / lower_fixed
        print("rate", k, "utility_gain_at_least", float(gap))
        assert gap > 0
