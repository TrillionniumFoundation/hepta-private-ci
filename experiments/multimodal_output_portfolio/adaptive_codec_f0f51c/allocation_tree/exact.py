"""A fully enumerated four-output stochastic control problem with costly formation.

No data or privileged access is required. This is a deliberately small synthetic
model. All transition, price and utility parameters are dyadic rational numbers.
"""

import json
from fractions import Fraction as F
from itertools import product
from pathlib import Path

HORIZON = 3
ARMS = range(1, 9)
PAIRS = (1, 0, 3, 2)


def bit(x, i):
    return (x >> i) & 1


def stop(context, state):
    q = [F(1) if bit(state, i) else F(2 + 3 * bit(context, i), 8) for i in range(4)]
    return sum(q) / 8 + min(q) / 2 - (q[1] - q[3]) ** 2 / 16


def terms(context, state, action):
    if action not in ARMS:
        raise ValueError("expected an investment")
    i, rule = divmod(action - 1, 2)
    p = F(6 + 3 * bit(context, i) + 2 * bit(state, PAIRS[i]) + 5 * rule, 16)
    cost = F(2 + i + 3 * rule, 128)
    curvature = F(1 + rule, 32)
    return state | (1 << i), p, cost, curvature


def continuation(context, state, action, value):
    successor, p, fee, chi = terms(context, state, action)

    def f(y):
        if not -1 <= y <= 1:
            raise ArithmeticError("out of monotonicity interval")
        return y - fee - chi * y * y

    return (1 - p) * f(value[state]) + p * f(value[successor])


def closed(context, available=ARMS):
    terminal = [stop(context, s) for s in range(16)]
    value = terminal
    steps = []
    for _ in range(HORIZON):
        rows = [
            [terminal[s]] + [continuation(context, s, a, value) for a in available]
            for s in range(16)
        ]
        value = [max(row) for row in rows]
        steps.append(rows)
    return value[0], steps


def committed(context):
    # Enumerate all lengths and ordered actions, including repetitions.
    # Cache a suffix only after computing its value for every outcome state.
    all_offers = {(): [stop(context, s) for s in range(16)]}
    for n in range(1, HORIZON + 1):
        for seq in product(ARMS, repeat=n):
            all_offers[seq] = [
                continuation(context, s, seq[0], all_offers[seq[1:]]) for s in range(16)
            ]
    best = max(all_offers, key=lambda seq: all_offers[seq][0])
    return best, all_offers[best][0], len(all_offers)


def explain(context, steps):
    distribution = {(0, HORIZON): F(1)}
    hist = [F(0) for _ in range(9)]
    while distribution:
        (s, left), mass = distribution.popitem()
        if left == 0:
            continue
        row = steps[left - 1][s]
        a = row.index(max(row))
        hist[a] += mass
        if a:
            succ, p, _, _ = terms(context, s, a)
            for new, weight in ((s, 1 - p), (succ, p)):
                k = (new, left - 1)
                distribution[k] = distribution.get(k, 0) + mass * weight
    return hist


def experiment():
    rows = []
    totals = [F(0) for _ in range(9)]
    for context in range(16):
        optimum, table = closed(context)
        seq, prior, count = committed(context)
        low, _ = closed(context, range(1, 9, 2))
        high, _ = closed(context, range(2, 9, 2))
        if optimum < max(prior, low, high):
            raise AssertionError("restricted arm exceeded optimal value")
        visits = explain(context, table)
        totals = [t + w / 16 for t, w in zip(totals, visits, strict=True)]
        rows.append(
            {
                "context": context,
                "optimal": str(optimum),
                "commit": str(prior),
                "sequence": seq,
                "precommitted_paths": count,
                "low_only": str(low),
                "high_only": str(high),
                "first": table[-1][0].index(optimum),
                "gain": str(optimum - prior),
            }
        )
    means = {
        key: sum(F(r[key]) for r in rows) / 16
        for key in ("optimal", "commit", "low_only", "high_only", "gain")
    }
    return {
        "synthetic": True,
        "contexts": rows,
        "exact_mean": {k: str(v) for k, v in means.items()},
        "mean": {k: float(v) for k, v in means.items()},
        "strict_adaptivity": sum(F(row["gain"]) > 0 for row in rows),
        "expected_actions": [float(x) for x in totals],
    }


if __name__ == "__main__":
    result = experiment()
    print(result["mean"], result["strict_adaptivity"], result["expected_actions"])
    with Path("tree_exact_v1.json").open("x") as stream:
        print(json.dumps(result, indent=2), file=stream)
