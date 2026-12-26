"""Exact identified sets of paired clipped payoffs from seven bin masses.

All arithmetic is rational. Bins must refer to the SAME gross as execution;
the current MID classifier alone does not establish that assumption.
"""
from fractions import Fraction as F
import json
from pathlib import Path

K, COST = F(4), F(1, 10)
EDGES = [None, F(-10), F(-3), F(-1), F(1), F(3), F(10), None]


def clip(x):
    return min(K, max(-K, x))


def pair(g):
    return clip(g - COST), clip(-g - COST)


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def hull(points):
    points = sorted(set(points))
    if len(points) <= 2:
        return points
    lower, upper = [], []
    for p in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def bin_hull(k):
    # Beyond all four clipping knots both outputs are constant. Taking the
    # closure of an open bin changes only unattained endpoints, not inf/sup.
    knots = [-K + COST, K + COST, -K - COST, K - COST]
    lo = EDGES[k] if EDGES[k] is not None else min(knots) - 1
    hi = EDGES[k + 1] if EDGES[k + 1] is not None else max(knots) + 1
    # Finite bins outside the clipping knots need no artificial truncation.
    if EDGES[k] is None:
        lo = min(lo, hi)
    if EDGES[k + 1] is None:
        hi = max(lo, hi)
    assert lo <= hi
    return hull([pair(g) for g in [lo, hi] + [q for q in knots if lo <= q <= hi]])


def feasible(probabilities):
    assert len(probabilities) == 7 and sum(probabilities) == 1
    assert all(p >= 0 for p in probabilities)
    result = [(F(0), F(0))]
    for k, p in enumerate(probabilities):
        if p:
            result = hull([(a[0] + p * b[0], a[1] + p * b[1])
                           for a in result for b in bin_hull(k)])
    assert all(x + y <= 0 for x, y in result)
    return result


def result(probabilities):
    vertices = feasible(probabilities)
    low = [min(v[i] for v in vertices) for i in range(2)]
    high = [max(v[i] for v in vertices) for i in range(2)]
    return dict(probabilities=list(map(str, probabilities)),
                vertices=[[str(x), str(y)] for x, y in vertices],
                marginal_lower=list(map(str, low)), marginal_upper=list(map(str, high)),
                robust_deterministic_one_trade_value=str(max(F(0), *low)),
                optimistic_deterministic_one_trade_value=str(max(F(0), *high)))


def main():
    central = [F(0), F(0), F(0), F(1), F(0), F(0), F(0)]
    poly = feasible(central)
    assert set(poly) == {(F(-11, 10), F(9, 10)), (F(9, 10), F(-11, 10))}
    worlds = [pair(F(9, 10)), pair(F(-9, 10))]
    assert worlds == [(F(4, 5), F(-1)), (F(-1), F(4, 5))]
    assert [0 if x > y else 1 for x, y in worlds] == [0, 1]
    assert F(9, 10) + F(9, 10) > -2 * COST
    # An exhaustive rational grid is a secondary implementation check;
    # completeness follows from the affine pieces and convex expectations.
    for k in range(7):
        p = [F(int(j == k)) for j in range(7)]
        vertices = feasible(p)
        for j in range(-200, 201):
            g = F(j, 10)
            if (EDGES[k] is None or g >= EDGES[k]) and (EDGES[k + 1] is None or g <= EDGES[k + 1]):
                v = pair(g)
                assert all(min(x[i] for x in vertices) <= v[i] <= max(x[i] for x in vertices) for i in range(2))
    out = dict(schema='hepta.wsp.seven-bin-payoff-identified-set.v1', synthetic=True,
               clip=str(K), symmetric_cost=str(COST), edges=[str(x) if x is not None else None for x in EDGES],
               closure='Endpoints are closure bounds if a bin boundary is open.',
               method='Weighted Minkowski sum of convex hulls of the shared-gross clipped Call/Put curve.',
               cases=dict(central=result(central), uniform=result([F(1, 7)] * 7),
                          extreme_balanced=result([F(1, 2), F(0), F(0), F(0), F(0), F(0), F(1, 2)])),
               same_bin_opposite_optimal_action=[dict(gross=str(g), call=str(pair(g)[0]), put=str(pair(g)[1])) for g in [F(9, 10), F(-9, 10)]],
               qualification='Requires bin probabilities conditional on the relevant execution state, known cost, and bins of the execution gross. Current MID-return bin probabilities do not establish these conditions.',
               limits='One-payment result only. Accumulated-credit NDU and continuation values require their own joint state/transition law.')
    Path(__file__).with_name('bin_bounds.json').write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out))


if __name__ == '__main__':
    main()
