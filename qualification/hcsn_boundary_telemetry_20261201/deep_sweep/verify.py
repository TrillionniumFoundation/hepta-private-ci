"""Exhaustive small-grid, signed coincident-knot, deep-path and rational checks."""
from collections import defaultdict
from fractions import Fraction as F
import json
import numpy as np

from model import FEATURE_SCALE, Lookup, choose_grid, forward, layer1_costs, layer2_costs, lookup, with_bias


def continuous_events(a, x, thresholds, costs, left, right):
    """Exact rational fixed-coordinate minima, including values only attained at knots."""
    up, down = defaultdict(int), defaultdict(int)
    for offset, gain, values in zip(a, x, costs):
        if gain == 0:
            continue
        for k, cut in enumerate(thresholds):
            root = F(int(cut - offset), int(gain))
            if left <= root <= right:
                if gain > 0:
                    up[root] += int(values[k + 1] - values[k])
                else:
                    down[root] += int(values[k] - values[k + 1])
    points = sorted(set(up) | set(down) | {F(left), F(right)})
    direct = lambda z: sum(int(row[sum(aa + z * xx >= c for c in thresholds)]) for aa, xx, row in zip(a, x, costs))
    complete = {points[0]: direct(points[0])}
    for l, r in zip(points, points[1:]):
        complete[(l+r)/2] = complete[l] + down[l]
        complete[r] = complete[(l+r)/2] + up[r]
    assert complete == {z: direct(z) for z in complete}
    return min(complete, key=complete.get), min(complete.values()), len(complete)


def check():
    rng = np.random.default_rng(26331)
    cases = 0
    cells = 0
    for _ in range(120):
        n = 17
        cuts = np.array([-7, 1, 6])
        a = rng.integers(-12, 13, size=n)
        x = rng.integers(-4, 5, size=n)
        c = rng.integers(-20, 21, size=(n, 4))
        prior = rng.integers(-8, 9)
        k = choose_grid(a, x, c, cuts, prior, bound=8)
        grid = np.arange(-8, 9)
        truth = np.array([c[np.arange(n), np.searchsorted(cuts, a+x*t, side='right')].sum() for t in grid])
        winners = grid[truth == truth.min()]
        assert k == winners[np.argmin(abs(winners-prior))]
        cases += 1
        _, _, ncells = continuous_events(a.tolist(), x.tolist(), cuts.tolist(), c.tolist(), -8, 8)
        cells += ncells
    # Both rows demand the upper bin: with opposite slopes, only q=0 satisfies both.
    x = np.array([-1, 1, 0])
    a = np.zeros(3, dtype=int)
    c = np.array([[1, 0], [1, 0], [2, 2]])
    isolated = choose_grid(a, x, c, np.array([0]), -2, bound=2)
    zk, val, _ = continuous_events(a.tolist(), x.tolist(), [0], c.tolist(), -2, 2)
    assert isolated == zk == 0 and val == 2
    deep = 0
    max_gap = 0.
    prices = lookup('native')
    t = Lookup(np.array([-3, 0, 2]) * FEATURE_SCALE, prices.centers, prices.values)
    for _ in range(4):
        # Enumerate every possible weight in every coordinate of a complete two-hidden-stage net.
        x = with_bias(rng.integers(-2, 3, size=(14, 3))*FEATURE_SCALE)
        w1, w2 = rng.integers(-3, 4, size=(4, 2)), rng.integers(-3, 4, size=(5, 2))
        target, coef, intercept = rng.normal(size=(14, 3)), rng.normal(size=(4, 3)), rng.normal(size=3)
        z1, h1, z2, h2 = forward(x, w1, w2, t)
        for layer, m, z, feature in [(1,w1,z1,x),(2,w2,z2,h1)]:
            for j in range(m.shape[1]):
                pair = slice(2*j,2*j+2)
                if layer == 1:
                    costs = layer1_costs(z2 - h1[:,pair] @ w2[pair], w2[pair], t, coef, intercept, target)
                else:
                    other = h2 @ coef + intercept - h2[:,pair] @ coef[pair]
                    costs = layer2_costs(other, coef[pair], t, target)
                for k in range(m.shape[0]):
                    orig = m[k,j]
                    winner = choose_grid(z[:,j] - feature[:,k] * orig, feature[:,k], costs, t.cuts, orig, bound=4)
                    exact = []
                    for q in range(-4,5):
                        m[k,j] = q
                        prediction = forward(x,w1,w2,t)[3] @ coef + intercept
                        exact.append(np.square(prediction - target).sum())
                    m[k,j] = orig
                    gap = exact[winner+4] - min(exact)
                    max_gap = max(gap, max_gap)
                    assert gap < 1e-9
                    deep += 1
    return dict(random_grid_and_continuous_designs=cases,rational_partition_values_tested=cells,
                isolated_winner=isolated,isolated_cost=val,deep_end_to_end_coordinates=deep,
                largest_gap_to_exhaustive_loss=float(max_gap))


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
