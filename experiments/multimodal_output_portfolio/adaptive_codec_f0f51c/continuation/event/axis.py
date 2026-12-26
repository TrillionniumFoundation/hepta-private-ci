"""Exact binary64 switch partitions and a vectorized four-root Bellman sweep."""

from fractions import Fraction

import numpy as np
import recursive_value as rv
from blend_rule import sample_weights
from outcome import utility
from policy_tree import AT, FROM, MENU, PRICE, SCALE, shapes

TOP = np.uint64(1 << 63)
ALL = np.uint64(2**64 - 1)
RADIUS = Fraction(1, 4)
TOL = 1e-10


def rank(numbers):
    x = np.asarray(numbers, dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError("finite words only")
    v = x.view(np.uint64)
    return v ^ np.where((v & TOP) != 0, ALL, TOP)


def value(order):
    k = np.asarray(order, dtype=np.uint64)
    return (k ^ np.where((k & TOP) == 0, ALL, TOP)).view(np.float64)


def interval(center, radius=RADIUS):
    if not np.isfinite(center) or abs(center) > 100 or not Fraction(0) <= radius <= 1:
        raise ValueError("bounded independent axis")
    a = Fraction(float(center)) - radius
    b = Fraction(float(center)) + radius
    lo = float(a)
    hi = float(b)
    if Fraction(lo) < a:
        lo = np.nextafter(lo, np.inf)
    if Fraction(hi) > b:
        hi = np.nextafter(hi, -np.inf)
    if lo == 0:
        lo = -0.0
    if hi == 0:
        hi = 0.0
    if not (
        a <= Fraction(float(lo)) <= Fraction(float(center)) <= Fraction(float(hi)) <= b
    ):
        raise ArithmeticError("inward rounding")
    if (
        Fraction(float(np.nextafter(lo, -np.inf))) >= a
        or Fraction(float(np.nextafter(hi, np.inf))) <= b
    ):
        raise ArithmeticError("not maximal")
    return rank(lo), rank(hi)


def partition(unshifted, bias, component):
    if (
        unshifted.dtype != np.float64
        or bias.dtype != np.float64
        or unshifted.ndim != 3
        or unshifted.shape[1:] != (5, 4)
        or bias.shape != (4,)
        or component not in range(3)
        or not np.isfinite(unshifted).all()
        or not np.isfinite(bias).all()
        or np.max(np.abs(unshifted)) > 100
        or np.max(np.abs(bias)) > 100
    ):
        raise ValueError("linear head")
    k = component
    scores = unshifted + bias
    scores[:, :, k] = -np.inf
    winner = scores.argmax(2)
    threshold = scores.max(2)
    own = unshifted[:, :, k]
    lo, hi = interval(bias[k])

    def reaches(point, src, level, incumbent):
        s = np.add(src, value(point))
        return (s > level) | ((s == level) & (k < incumbent))

    first = reaches(lo, own, threshold, winner)
    last = reaches(hi, own, threshold, winner)
    if np.any(first & ~last):
        raise ArithmeticError("nonmonotone threshold")
    row, node = np.nonzero(last & ~first)
    starts = np.where(first, k, winner)
    args = own[row, node], threshold[row, node], winner[row, node]
    low = np.full(len(row), lo, dtype=np.uint64)
    high = np.full(len(row), hi, dtype=np.uint64)
    for _ in range(64):
        if ((high - low) <= 1).all():
            break
        mid = low + ((high - low) >> np.uint64(1))
        test = reaches(mid, *args)
        high = np.where(test, mid, high)
        low = np.where(test, low, mid)
    if (
        not ((high - low) == 1).all()
        or reaches(low, *args).any()
        or not reaches(high, *args).all()
    ):
        raise ArithmeticError("adjacent representable endpoints")
    event, group = np.unique(high, return_inverse=True)
    lower = np.r_[np.uint64(lo), event]
    upper = np.r_[event - np.uint64(1), np.uint64(hi)]
    if (lower > upper).any() or lower.dtype != np.uint64 or upper.dtype != np.uint64:
        raise ArithmeticError("invalid plateau")
    point = np.clip(rank(bias[k]), lower, upper)
    return starts, row, node, group + 1, lower, upper, point


def bellman_series(q, p):
    if q.ndim != 3 or q.shape[1:] != (4, len(MENU)) or p.shape != (4,):
        raise ValueError("root block")
    table = np.rint(SCALE * p[None, :, None] * rv.transform(q, 1.0)).astype(np.int64)
    debit = np.rint(p * PRICE * SCALE).astype(np.int64)
    cache = {}
    values = []
    for form in shapes("flex"):
        score = np.zeros(len(q), dtype=np.int64)
        for path, states, bits in form:
            key = (path, states)
            if key not in cache:
                a = table[:, states[0], :][:, AT[path]].copy()
                for z in states[1:]:
                    a += table[:, z, :][:, AT[path]]
                cache[key] = a.max(1)
            score += cache[key] - bits * debit[list(states)].sum()
        values.append(score)
    return np.maximum.reduce(values) / SCALE


def sweep(law, grades, y, unshifted, bias, k):
    starts, row, node, group, lower, upper, point = partition(unshifted, bias, k)
    ok = starts == y[:, None]
    grade = grades.copy()
    grade[:, :, 0] = ok
    initial = utility(grade)
    weight = sample_weights(law.actor)
    base = rv.estimate(law, initial)
    one = grade.copy()
    one[:, :, 0] = 1
    zero = grade.copy()
    zero[:, :, 0] = 0
    effect = utility(one) - utility(zero)
    sign = (k == y[row]).astype(int) - ok[row, node].astype(int)
    # Store changes before conditional smoothing. Only the root of the touched row can move.
    change = (
        (weight[row] * sign)[:, None]
        * effect[row]
        * (FROM[None, :, 0] == node[:, None])
    )
    delta = np.zeros(len(point))
    for b in range(4):
        selected = (law.b[row] == b) & (sign != 0)
        buckets, index = np.unique(group[selected], return_inverse=True)
        positions = np.r_[0, buckets]
        jumps = np.zeros((len(positions), 4, len(MENU)))
        np.add.at(jumps, (index + 1, law.z[row[selected]]), change[selected])
        sums = np.cumsum(jumps, axis=0)
        denom = (1 + rv.TAU) * base.mass[b][None, :, None]
        if (denom <= 0).any():
            raise ValueError("no support")
        q = base.q[b][None] + (sums + rv.TAU * sums.mean(1, keepdims=True)) / denom
        h = bellman_series(q, base.conditional[b])
        contribution = base.p[b] * rv.transform(h, 1.0)
        delta[positions] += np.diff(contribution, prepend=0.0)
    result = np.cumsum(delta)
    if not np.isfinite(result).all():
        raise ArithmeticError("invalid value")
    return {
        "lower": lower,
        "upper": upper,
        "point": point,
        "objective": result,
        "switches": len(row),
        "changing_matches": int(np.count_nonzero(sign)),
    }


def pick(curves, bias):
    peak = max(float(c["objective"].max()) for c in curves)
    options = []
    for k, c in enumerate(curves):
        valid = np.flatnonzero(c["objective"] >= peak - TOL)
        for i in valid:
            proposal = value(c["point"][i])
            distance = abs(Fraction(float(proposal)) - Fraction(float(bias[k])))
            if distance > RADIUS:
                raise ArithmeticError("infeasible representative")
            options.append((distance, k, int(i)))
    distance, k, i = min(options)
    proposal = bias.copy()
    proposal[k] = value(curves[k]["point"][i])
    c = curves[k]
    return proposal, {
        "axis": k,
        "distance": float(distance),
        "no_update": distance == 0,
        "plateau": [int(c["lower"][i]), int(c["upper"][i])],
        "index": i,
        "max": peak,
        "objective": float(c["objective"][i]),
        "within_tolerance": len(options),
    }
