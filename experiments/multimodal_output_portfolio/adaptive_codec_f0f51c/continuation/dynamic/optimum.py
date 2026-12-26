"""Pairwise active-set optimizer with exact final proof on the installed lottery."""

from collections import defaultdict
from fractions import Fraction

import numpy as np

from reservation import BIT, DEN, LIMIT, STATES, atom, parse, valid

TICK = 1 << 32


def freeze(arm, alloc):
    # Every extreme point is either a pure action, or a pair straddling the budget.
    pairs = sorted(alloc)
    counts = {v: int(alloc[v] * TICK) for v in pairs}
    remainder = TICK - sum(counts.values())
    if not 0 <= remainder <= len(pairs):
        raise ArithmeticError("probabilities")
    for v in sorted(pairs, key=lambda v: counts[v] - alloc[v] * TICK)[:remainder]:
        counts[v] += 1
    deployed = defaultdict(int)
    for row, count in counts.items():
        if len(row) == 2:
            ((cheap, a), (extra, b)) = row
            higher = count * b // (a + b)
            deployed[extra] += higher
            deployed[cheap] += count - higher
        else:
            deployed[row[0][0]] += count
    result = tuple((p, num) for p, num in sorted(deployed.items()) if num)
    check(arm, result)
    return result


def check(arm, policy):
    if (
        not 1 <= len(policy) <= 64
        or any(type(n) is not int or n <= 0 for _, n in policy)
        or len({p for p, _ in policy}) != len(policy)
        or sum(n for _, n in policy) != TICK
    ):
        raise ValueError("invalid lottery")
    cost = sum(n * valid(arm, p) for p, n in policy)
    if cost > LIMIT * TICK:
        raise ValueError("average reservation")
    return cost


def decode(arm, policy):
    out = tuple((parse(p), n) for p, n in policy)
    check(arm, out)
    return out


def center(market, arm, policy, hazard):
    check(arm, policy)
    q = [0] * 4
    bits = [0] * 4
    for plan, num in policy:
        v, b = market.features(plan, hazard)
        for z in STATES:
            q[z] += num * v[z]
            bits[z] += num * b[z]
    scale = market.den * DEN * TICK
    h = sum(
        market.weights[z] * (q[z] * (scale - q[z]) - market.fee * bits[z] * scale)
        for z in STATES
    )
    return q, bits, scale, Fraction(h, market.mass * scale**2)


def certify(market, arm, policy):
    q, _, scale, value = center(market, arm, policy, int(arm != "naive"))
    linear, pair = atom(market, arm, q, scale)
    const = Fraction(
        sum(market.weights[z] * q[z] ** 2 for z in STATES), market.mass * scale**2
    )
    upper = const + linear / (market.mass * scale * market.den * DEN)
    if not value <= upper <= Fraction(1, 2):
        raise ArithmeticError("invalid support bound")
    return value, upper, pair


def fit(market, arm, max_steps=500):
    weights = np.array(market.weights, dtype=float) / market.mass
    hazard = int(arm != "naive")
    cache = {}

    def point(vertex):
        if vertex not in cache:
            item = np.zeros(5)
            for plan, n in vertex:
                q, b = market.features(plan, hazard)
                item[:4] += n * np.array([v / (DEN * market.den) for v in q])
                item[4] += n * (weights @ np.asarray(b)) / (BIT * DEN)
            cache[vertex] = item / sum(n for _, n in vertex)
        return cache[vertex]

    def best(current):
        den = 1 << 50
        x = [round(float(v) * den) for v in current[:4]]
        return atom(market, arm, x, den)[1]

    start = best(np.zeros(5))
    alloc = {start: 1.0}
    peaks = 1
    for step in range(1, max_steps + 1):
        x = sum(m * point(a) for a, m in alloc.items())
        v = best(x)
        grad = np.r_[weights * (1 - 2 * x[:4]), -1.0]
        gap = float((point(v) - x) @ grad)
        if gap <= 2e-13:
            break
        leave = min(alloc, key=lambda a: float(point(a) @ grad))
        direction = point(v) - point(leave)
        linear = float(grad @ direction)
        energy = float(2 * weights @ (direction[:4] ** 2))
        if linear <= 0 or leave == v:
            raise ArithmeticError("invalid ascent")
        t = min(alloc[leave], linear / energy) if energy else alloc[leave]
        alloc[leave] -= t
        if alloc[leave] == 0:
            del alloc[leave]
        alloc[v] = alloc.get(v, 0) + t
        peaks = max(peaks, len(alloc))
    policy = freeze(arm, alloc)
    value, upper, _ = certify(market, arm, policy)
    if upper - value > Fraction(1, 10**9):
        raise ArithmeticError(("unclosed", arm, float(upper - value), step, len(alloc)))
    cost = check(arm, policy)
    return {
        "policy": policy,
        "steps": step,
        "peak": peaks,
        "reservation": cost / TICK,
        "lower": float(value),
        "upper": float(upper),
        "gap": float(upper - value),
        "risk_executed": float(center(market, arm, policy, 1)[3]),
    }
