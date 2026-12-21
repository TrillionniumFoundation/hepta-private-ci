"""Exact finite fixtures; no learned model, statistical interval, or deployed solver."""
from fractions import Fraction as F
from itertools import product


def support_center(interval, children):
    lo, hi = interval
    left, right = children
    assert 0 <= lo <= hi <= 1 and min(children) >= 0
    center, radius = (lo + hi) / 2, (hi - lo) / 2
    return center * left + (1 - center) * right + radius * abs(left - right)


def endpoint_table(interval, children):
    return [(p, p * children[0] + (1 - p) * children[1]) for p in interval]


def box_table(interval, left_range, right_range):
    # Direct enumeration of all 2x2x2 box vertices; never calls support_center.
    return [(p, left, right, p * left + (1 - p) * right)
            for p, left, right in product(interval, left_range, right_range)]


def probes(interval):
    lo, hi = interval
    return tuple(lo + F(k, 4) * (hi - lo) for k in range(5))


def ledger(cost):
    assert cost >= 0
    return {"root_planning": cost / 4, "branch_planning_dispatch": cost / 4,
            "stop_submission": cost / 2}


def terminal_laws(cost):
    assert 0 <= cost <= F(1, 2)
    return [(F(3, 4), cost), (F(1, 4), cost + 2)], [(F(1), cost + 1)]


def mixture(p, left, right):
    assert 0 <= p <= 1
    return [(p * q, loss) for q, loss in left] + [((1 - p) * q, loss) for q, loss in right]


def hinge(rows, eta):
    assert sum((q for q, _ in rows), F(0)) == 1 and all(q >= 0 for q, _ in rows)
    return sum((q * max(loss - eta, F(0)) for q, loss in rows), F(0))


def upper_tail(rows, alpha):
    assert 0 < alpha < 1 and sum((q for q, _ in rows), F(0)) == 1
    remaining, total = 1 - alpha, F(0)
    for q, loss in sorted(rows, key=lambda item: item[1], reverse=True):
        assert q >= 0
        take = min(q, remaining)
        total += take * loss
        remaining -= take
    assert remaining == 0
    return total / (1 - alpha)


def critic_box(truth, bias):
    assert bias in (-1, 0, 1)
    errors = (F(1, 16), F(1, 8))
    estimates = tuple(value + bias * error for value, error in zip(truth, errors, strict=True))
    ranges = tuple((max(F(0), estimate - error), max(F(0), estimate + error))
                   for estimate, error in zip(estimates, errors, strict=True))
    return estimates, errors, ranges
