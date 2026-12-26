"""Finite differences and lower-support tests for simultaneous exposure and utility controls."""
import numpy as np
from resource_opt import require
from shield_oracle import Oracle, capacity, rounded
from shield_fit import Supports
from filtered_market import Market
from test_filtered import fixture


def check():
    rng = np.random.default_rng(99601)
    m = Market(*fixture())
    cap = capacity()
    points = rng.uniform(.008, .075, (10, 120))
    oracle = Oracle(m, rounded(points[0]))
    zero = oracle(oracle.reference, False)
    require(np.array_equal(zero[0], np.zeros(17)) and np.array_equal(zero[1], np.zeros(4+len(oracle.people))), "reference")
    support = Supports()
    support.add(oracle.reference, *oracle(oracle.reference))
    gap = excess = 0.
    changes = 0
    for x in points:
        f, g, df, dg = oracle(x)
        u = rng.uniform(-.3, .3, 120)
        derivative = np.vstack((df, dg))
        center = np.r_[f, g]
        directional = derivative @ u
        # The first sample is within one Q24 lot of the reference point. At a
        # change of maximizer check the two one-sided inequalities separately.
        for h in (2.e-6, 2.e-7, 2.e-8):
            a, b = [np.concatenate(oracle(x+step*u, False)) for step in (h, -h)]
            require((center+h*directional-a).max() < 1.e-12 and
                    (center-h*directional-b).max() < 1.e-12, "two-sided supports")
            sets = [(oracle.raw(pt, False)-oracle.base).argmax(0) for pt in (x-h*u, x, x+h*u)]
            if np.array_equal(sets[0], sets[1]) and np.array_equal(sets[1], sets[2]):
                break
            changes += 1
        else:
            raise ValueError("no smooth check")
        probe = (a-b)/(2*h)
        gap = max(gap, np.max(abs(probe-derivative @ u)))
        for y in points:
            p = np.concatenate(oracle(y, False))
            excess = max(excess, np.max(np.r_[f, g]+derivative @ (y-x)-p))
        support.add(x, f, g, df, dg)
    y, low = support.solve()
    require((cap @ y).max() <= 1.+1.e-11 and low <= 1.e-9 and excess < 1.e-11 and gap < 1.e-7, "support")
    require(changes > 0, "switch covered")
    return float(gap), float(excess), low, changes


if __name__ == "__main__":
    print(check())
