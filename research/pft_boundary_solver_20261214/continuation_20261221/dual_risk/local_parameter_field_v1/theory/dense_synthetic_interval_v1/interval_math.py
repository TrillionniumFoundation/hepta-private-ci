"""Bounded rational enclosures for small full-vocabulary synthetic problems."""
from fractions import Fraction
from functools import lru_cache
from math import isfinite, isqrt

BITS = 112
MAX_TERMS = 128
GRID = 1 << BITS
EPS = Fraction(1, 1 << (BITS + 16))


def rational(x):
    if isinstance(x, (complex, bool)):
        raise ValueError("finite real scalar required")
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, (complex, bool)) or not isfinite(float(x)):
        raise ValueError("finite real scalar required")
    return Fraction.from_float(float(x))


def outward(x, upper=False):
    scaled = x * GRID
    k = scaled.numerator // scaled.denominator
    if upper and Fraction(k) < scaled:
        k += 1
    return Fraction(k, GRID)


def sqrt_bounds(x):
    x = rational(x)
    if x < 0:
        raise ValueError("negative squared norm")
    k = isqrt((x.numerator << (2 * BITS)) // x.denominator)
    lo = Fraction(k, GRID)
    return lo, lo if lo * lo == x else Fraction(k + 1, GRID)


def exp_bounds(x):
    x = rational(x)
    if abs(x) > 256:
        raise ValueError("predeclared exponential range exceeded")
    negative = x < 0
    t, squarings = abs(x), 0
    while t > Fraction(1, 2):
        t /= 2
        squarings += 1
    term, total = Fraction(1), Fraction(1)
    for k in range(MAX_TERMS):
        next_term = term * t / (k + 1)
        tail = next_term / (1 - t / (k + 2))
        if tail <= EPS:
            lo, hi = outward(total), outward(total + tail, True)
            break
        total += next_term
        term = next_term
    else:
        raise ArithmeticError("exponential series budget exhausted")
    for _ in range(squarings):
        lo, hi = outward(lo * lo), outward(hi * hi, True)
    if negative:
        lo, hi = outward(1 / hi), outward(1 / lo, True)
    return lo, hi


def _atanh_log(t):
    power, total, t2 = t, Fraction(0), t * t
    for k in range(MAX_TERMS):
        total += power / (2 * k + 1)
        power *= t2
        tail = 2 * power / ((2 * k + 3) * (1 - t2))
        if tail <= EPS:
            return 2 * total, 2 * total + tail
    raise ArithmeticError("logarithm series budget exhausted")


@lru_cache(maxsize=1)
def log2_bounds():
    lo, hi = _atanh_log(Fraction(1, 3))
    return outward(lo), outward(hi, True)


def log_bounds(x):
    x = rational(x)
    if x <= 0:
        raise ValueError("logarithm requires a positive rational")
    y, exponent = x, 0
    while y >= 2 and exponent < 1024:
        y /= 2
        exponent += 1
    while y < 1 and exponent > -1024:
        y *= 2
        exponent -= 1
    if not 1 <= y < 2:
        raise ValueError("predeclared logarithm range exceeded")
    lo, hi = _atanh_log((y - 1) / (y + 1))
    l2, u2 = log2_bounds()
    if exponent >= 0:
        lo, hi = lo + exponent * l2, hi + exponent * u2
    else:
        lo, hi = lo + exponent * u2, hi + exponent * l2
    return outward(lo), outward(hi, True)


def magnitude_bounds(lo, hi):
    if lo > hi:
        raise ValueError("reversed interval")
    lower = 0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
    return rational(lower), max(abs(lo), abs(hi))


def norm_bounds(intervals):
    magnitudes = [magnitude_bounds(lo, hi) for lo, hi in intervals]
    return (sqrt_bounds(sum(a * a for a, _ in magnitudes))[0],
            sqrt_bounds(sum(b * b for _, b in magnitudes))[1])


def cell(z, writable, label, v, q, multiplier):
    z, v = list(map(rational, z)), list(map(rational, v))
    q, multiplier = rational(q), rational(multiplier)
    if q <= 0 or multiplier < 0 or len(set(writable)) != len(writable):
        raise ValueError("invalid metric, multiplier or writable set")
    if any(not isinstance(j, int) or not 0 <= j < len(z) for j in writable):
        raise ValueError("invalid writable coordinate")
    if label not in writable or len(writable) != len(v):
        raise ValueError("true label must be a writable coordinate")
    logits = z.copy()
    for index, value in zip(writable, v):
        logits[index] += value
    shift = max(logits)
    weights = [exp_bounds(value - shift) for value in logits]
    total_lo = sum(lo for lo, _ in weights)
    total_hi = sum(hi for _, hi in weights)
    if total_lo <= 0:
        raise ArithmeticError("normalizer lacks a positive lower bound")
    gradient = []
    residual = []
    for index, value in zip(writable, v):
        lo = max(Fraction(0), weights[index][0] / total_hi)
        hi = min(Fraction(1), weights[index][1] / total_lo)
        target = int(index == label)
        gradient.append((lo - target, hi - target))
        residual.append((value / q + multiplier * (lo - target),
                         value / q + multiplier * (hi - target)))
    loss = (max(Fraction(0), shift + log_bounds(total_lo)[0] - logits[label]),
            shift + log_bounds(total_hi)[1] - logits[label])
    r2 = sum(max(abs(lo), abs(hi)) ** 2 for lo, hi in residual)
    error = q * sqrt_bounds(r2)[1]
    grad_lo, grad_hi = norm_bounds(gradient)
    sqrt2_hi = sqrt_bounds(Fraction(2))[1]
    derivative_lo = q * max(0, grad_lo - error / 2) ** 2 / (1 + multiplier * q / 2)
    derivative_hi = q * min(sqrt2_hi, grad_hi + error / 2) ** 2
    return {"loss": loss, "residual_squared_upper": r2, "distance_upper": error,
            "prox_loss": (max(Fraction(0), loss[0] - sqrt2_hi * error),
                          loss[1] + sqrt2_hi * error),
            "negative_derivative": (derivative_lo, derivative_hi)}


def energy(vs, qs):
    return sum(sum(rational(x) ** 2 for x in row) / (2 * rational(q))
               for row, q in zip(vs, qs))


def assess(logits, qs, writable, labels, vs, multiplier, alpha):
    if not 1 <= len(logits) <= 4 or not all(2 <= len(row) <= 8 for row in logits):
        raise ValueError("synthetic-only dimension budget exceeded")
    if not len(logits) == len(qs) == len(labels) == len(vs):
        raise ValueError("row count mismatch")
    multiplier, alpha = rational(multiplier), rational(alpha)
    if alpha <= 0:
        raise ValueError("positive boundary required")
    cells = [cell(z, writable, y, v, q, multiplier)
             for z, q, y, v in zip(logits, qs, labels, vs)]
    loss = tuple(sum(row["loss"][side] for row in cells) for side in (0, 1))
    boundary = tuple(sum(row["prox_loss"][side] for row in cells) for side in (0, 1))
    slope = tuple(sum(row["negative_derivative"][side] for row in cells)
                  for side in (0, 1))
    e = energy(vs, qs)
    penalty = sum(rational(q) * row["residual_squared_upper"] / 2
                  for q, row in zip(qs, cells))
    lower = e + multiplier * (loss[0] - alpha) - penalty
    if boundary[0] > alpha:
        side = "strictly_infeasible_prox"
    elif boundary[1] <= alpha:
        side = "feasible_prox"
    else:
        side = "unresolved"
    return {"cells": cells, "energy": e, "loss": loss, "prox_loss": boundary,
            "negative_derivative": slope, "dual_lower": lower,
            "strict_saved_feasible": loss[1] <= alpha, "prox_classification": side}


def finish(logits, qs, writable, labels, vs, slater, multiplier, alpha):
    alpha = rational(alpha)
    point = assess(logits, qs, writable, labels, vs, multiplier, alpha)
    anchor = assess(logits, qs, writable, labels, slater, multiplier, alpha)
    if anchor["loss"][1] > alpha / 2:
        raise ArithmeticError("stored Slater point lacks required margin")
    margin = min(Fraction(1, 100000000), alpha / 8)
    boundary = alpha - margin
    loss_upper, anchor_upper = point["loss"][1], anchor["loss"][1]
    mixing = (Fraction(0) if loss_upper <= boundary
              else (loss_upper - boundary) / (loss_upper - anchor_upper))
    exact = [[(1 - mixing) * rational(x) + mixing * rational(y)
              for x, y in zip(row, arow)] for row, arow in zip(vs, slater)]
    saved = [[float(x) for x in row] for row in exact]
    storage_error = sqrt_bounds(2)[1] * sum(sqrt_bounds(sum(
        (rational(x) - target) ** 2 for x, target in zip(row, erow)))[1]
        for row, erow in zip(saved, exact))
    checked = assess(logits, qs, writable, labels, saved, multiplier, alpha)
    accepted = storage_error <= margin and checked["strict_saved_feasible"]
    return {"saved": saved, "mixing": mixing, "storage_error": storage_error,
            "reserved_margin": margin, "accepted": accepted,
            "energy": checked["energy"], "loss": checked["loss"],
            "dual_lower": point["dual_lower"],
            "gap": checked["energy"] - point["dual_lower"],
            "point": point, "slater_energy": anchor["energy"],
            "slater_loss": anchor["loss"]}


def fraction_record(x):
    x = rational(x)
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "approximate_float": float(x)}
