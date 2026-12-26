"""Separate path interpreter, literal resource DP, and a responsive-control example."""

import itertools
import json

import numpy as np

import menu
import pricing


def interpret(r, z, coin, follow):
    if not r.first:
        return 0, r.low, 0
    if not coin:
        return 0, 0, 1
    bit = z % 2 if r.first == 1 else z // 2
    option = (r.low, r.high)[bit]
    if option == 16:
        return 3 if follow else r.first, 0, 2
    return r.first, option, 1


def paths():
    data = np.zeros_like(menu.UNITS)
    for j, rule in enumerate(menu.RULES):
        high = 0
        for z, a, b in itertools.product(range(4), range(8), range(8)):
            key = interpret(rule, z, a, b)
            data[z, j, menu.EVENTS.index(key)] += 1
            d, m, k = key
            high = max(high, k + m.bit_count())
            if k == 1:
                other = interpret(rule, z ^ (3 - rule.first), a, b)
                if other != key:
                    raise ArithmeticError("unobserved bit")
            if d.bit_count() > k or (d.bit_count() < k and m):
                raise ArithmeticError("fault path")
        if high != menu.COST[j]:
            raise ArithmeticError("reservation")
    np.testing.assert_array_equal(data, menu.UNITS)
    np.testing.assert_array_equal(menu.PROB @ menu.FAIL, menu.PROB @ menu.ATTEMPT / 8)
    return int(data.sum())


def slow(n, budget, g, active):
    dp = [0] * (budget + 1)
    for b, k in enumerate(n):
        for _ in range(k):
            dp = [max(
                dp[t - menu.COST[j]] + g[b][j] for j in active if menu.COST[j] <= t
            ) for t in range(budget + 1)]
    return dp[-1]


def linear_trials(rng):
    tests = 0
    for _ in range(40):
        n = rng.integers(0, 6, size=4).tolist()
        g = rng.integers(-9, 10, size=(4, 83)).tolist()
        for active in menu.MENUS.values():
            for budget in {0, sum(n), int(rng.integers(2 * sum(n) + 1)), 2 * sum(n)}:
                v = pricing.vertex(n, budget, g, active)
                if np.sum(v * g) != slow(n, budget, g, active):
                    raise ArithmeticError("integer maximum")
                tests += 1
    return tests


def fit(b, z, base, pred, n, unit):
    obs = menu.delivered(base, pred)
    prior, u = menu.table(b, z, obs[-1], unit=unit)
    # For one check use direct formation for each request and tree before grouping.
    reference = np.zeros_like(u)
    for i in range(4):
        for s in range(4):
            keep = (b == i) & (z == s)
            if not keep.sum():
                continue
            reference[i, s] = (
                obs[2][keep] @ menu.PROB[s].T
            ).mean(0)
    # Synthetic cases have exactly equal numbers in all cells.
    target = reference.mean(1, keepdims=True)
    if unit == "event":
        target = np.stack([
            (obs[2][b == i].mean(0) @ menu.PROB.transpose(0, 2, 1))
            for i in range(4)
        ])
    np.testing.assert_allclose(
        (8 * reference + target) / 9, u, atol=3e-16, rtol=0,
    )
    bounds = {}
    for name in menu.MENUS:
        result = pricing.solve(n, prior, u, name)
        pi = pricing.marginal(result)
        value, stats = menu.settle(b, z, obs, pi)
        if (stats[:, -2] > stats[:, -1] + 1e-13).any():
            raise ArithmeticError("cost")
        if (abs(value) > 0.25).any():
            raise ArithmeticError("domain")
        bounds[name] = result["limits"]
        q = np.einsum("bzj,bj->bz", u, pi)
        h = (prior * q * (1 - q)).sum(1)
        actual = float(np.average(h * (1 - h), weights=n))
        if abs(bounds[name][0] / 1e16 - actual) > 1e-14:
            raise ArithmeticError("rational bound")
    if any(lo > bounds["full"][1] for lo, hi in bounds.values()):
        raise ArithmeticError("subset exceeds full")
    return bounds


def example(unit):
    b = np.arange(16) // 4
    z = np.arange(16) % 4
    base = np.full((16, 4, 4), 0.1)
    base[:, :, 0] = 0
    y = base.copy()
    y[z % 2 == 0, 1, 2] = 1  # new voice helpful only given the low audio bit
    y[z % 2 == 1, 1, 0] = 1  # text correction helpful only with the other bit
    short = fit(b, z, base, y, [4, 4, 4, 4], unit)
    if short["full"][0] <= short["static"][1]:
        raise ArithmeticError("no response benefit")
    return short


def test():
    rng = np.random.default_rng(60291)
    history = paths()
    integer = linear_trials(rng)
    margins, width = [], []
    for i in range(24):
        n = rng.integers(0, 11, 4).tolist()
        n[i % 4] = 0
        n[(i + 1) % 4] += 1
        b = np.tile(np.arange(16) // 4, 8)
        z = np.arange(len(b)) % 4
        x, y = rng.random((2, len(b), 4, 4))
        x[:, :, 0] = x[:, :1, 0] > .5
        y[:, :, 0] = y[:, :, 0] > .5
        for unit in ("rule", "event"):
            d = fit(b, z, x, y, n, unit)
            width.extend(high - low for low, high in d.values())
            margins.append(d["full"][0] - max(d[k][1] for k in d if k != "full"))
    print(json.dumps({
        "paths": history,
        "event_count": len(menu.EVENTS),
        "costs": np.bincount(menu.COST).tolist(),
        "menus": {k: len(v) for k, v in menu.MENUS.items()},
        "linear_dp": integer,
        "random_optima": len(width),
        "max_width_1e16": max(width),
        "strict_full_dominance": sum(t > 0 for t in margins),
        "responsive_example_1e16": {u: example(u) for u in ("rule", "event")},
    }, indent=2))


if __name__ == "__main__":
    test()
