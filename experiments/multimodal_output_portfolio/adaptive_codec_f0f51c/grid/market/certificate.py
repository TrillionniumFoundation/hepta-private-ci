"""Reconstruct an exact tangent bound and allocation with rational input tables."""

from fractions import Fraction as R
from math import isfinite

import exact_budget as budget

D = 2**32


def exact(q):
    if type(q) is int:
        return R(q)
    if isinstance(q, R):
        return q
    if type(q) is not float or not isfinite(q):
        raise ValueError("nonfinite input")
    return R.from_float(q)


def checked(value):
    if type(value) is not int or value < 0:
        raise ValueError("unsigned integer needed")
    return value


def mixture(record):
    n = list(map(checked, record["counts"]))
    tickets = list(map(checked, record["tickets"]))
    cap = checked(record["budget"])
    if len(n) != 4 or not sum(n) or min(tickets) < 1 or sum(tickets) != D:
        raise ValueError("ticket law")
    mat = [[0] * 9 for _ in range(4)]
    for weight, h in zip(tickets, record["histograms"], strict=True):
        cost = 0
        for b, (r, x) in enumerate(zip(n, h, strict=True)):
            if len(x) != 9 or sum(map(checked, x)) != r:
                raise ValueError("assignment mismatch")
            for i, v in enumerate(x):
                cost += v * budget.COST[i]
                mat[b][i] += v * weight
        if cost > cap:
            raise ArithmeticError("hard budget exceeded")
    return [[R(v, D) for v in x] for x in mat]


def bound(record, group, table):
    w = mixture(record)
    n = record["counts"]
    value = R(0)
    g = []
    for b, nb in enumerate(n):
        a = list(map(exact, group[b]))
        if min(a) < 0 or abs(sum(a) - 1) > R(1, 10**12):
            raise ValueError("signal mass")
        a = [r / sum(a) for r in a]
        if len(a) != 4 or len(table[b]) != 4:
            raise ValueError("signals")
        u = [list(map(exact, q)) for q in table[b]]
        if not all(
            len(q) == 9 and min(q) >= -R(1, 10) and max(q) <= R(1, 4) for q in u
        ):
            raise ValueError("utility")
        q = [sum(v * m for v, m in zip(t, w[b], strict=True)) / max(1, nb) for t in u]
        h = sum(p * y * (1 - y) for p, y in zip(a, q, strict=True))
        value += R(nb, sum(n)) * h * (1 - h)
        g.append(
            [
                (1 - 2 * h)
                * sum(a[z] * (1 - 2 * q[z]) * u[z][j] for z in range(4))
                / sum(n)
                for j in range(9)
            ]
        )
    vertex = budget.linear(n, record["budget"], g)
    gap = sum(
        g[b][j] * (int(vertex[b, j]) - w[b][j]) for b in range(4) for j in range(9)
    )
    if gap < 0:
        raise ArithmeticError("upper bound below feasible value")
    if abs(exact(record["value"]) - value) > R(1, 10**12) or abs(
        exact(record["gap"]) - gap
    ) > R(1, 10**12):
        raise ArithmeticError("float versus rational")
    return value, gap, vertex


def limits(record, a, u):
    value, gap, _ = bound(record, a, u)
    scale = 10**16
    return [int((scale * value) // 1), int(-(-scale * (value + gap) // 1))]
