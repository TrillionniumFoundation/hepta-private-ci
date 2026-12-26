"""Exact target-aware ceiling over all quantized RGB blends in [0,1]."""

from fractions import Fraction
from functools import lru_cache

import numpy as np


@lru_cache(maxsize=32)
def limits(maximum):
    events = sorted(
        (Fraction(2 * j - 1, 2 * r), r, 2 * j - 1)
        for r in range(1, maximum + 1)
        for j in range(1, r + 1)
    )
    ratios, radii, odds = zip(*events, strict=True)
    first = np.asarray(
        [k for k, x in enumerate(ratios) if k == 0 or x != ratios[k - 1]]
    )
    levels = tuple(ratios[j] for j in first) + (Fraction(1),)
    return levels, np.asarray(radii), np.asarray(odds), first


def raster(p, q, w):
    if not isinstance(w, Fraction) or not 0 <= w <= 1 or w.denominator > 2**32:
        raise ValueError("invalid exact coefficient")
    n, d = w.numerator, w.denominator
    x = np.asarray(p, dtype=np.int64)
    y = np.asarray(q, dtype=np.int64)
    return ((2 * ((d - n) * x + n * y) + d) // (2 * d)).astype(np.uint8)


def optimum(p, q, y):
    if not (
        p.shape == q.shape == y.shape
        and all(z.dtype == np.uint8 for z in (p, q, y))
        and 0 < p.size <= 12288
    ):
        raise ValueError("incompatible RGB vectors")
    a = p.astype(np.int64).ravel()
    delta = q.ravel() - a
    bias = a - y.ravel()
    baseline = int(bias @ bias)
    peak = int(abs(delta).max())
    if not peak:
        return Fraction(0), baseline, 0
    # Bucket maxima avoid a new large fraction ordering for every possible amplitude.
    levels, r, odd, first = limits(min(255, ((peak + 15) // 16) * 16))
    count = np.bincount(delta + 255, minlength=511)
    total = np.bincount(delta + 255, weights=bias, minlength=511).astype(np.int64)
    # At a tie, increasing coordinates have advanced, decreasing ones have not.
    up = np.add.reduceat(2 * total[255 + r] + odd * count[255 + r], first)
    down = np.add.reduceat(-2 * total[255 - r] + odd * count[255 - r], first)
    after = baseline + np.cumsum(up + down)
    at = after - down
    if after[-1] != int((bias + delta) @ (bias + delta)):
        raise ArithmeticError("final SSE")
    j = int(at.argmin())
    k = int(after.argmin())
    best, w = min(
        (
            (baseline, Fraction(0)),
            (int(at[j]), levels[j]),
            (int(after[k]), (levels[k] + levels[k + 1]) / 2),
        )
    )
    check = (raster(p, q, w).astype(np.int64) - y).ravel()
    if best != int(check @ check):
        raise ArithmeticError("winner not realizable")
    return w, best, len(r)


def oracle(p, q, t, base):
    if (
        p.shape != q.shape
        or p.shape != t.shape
        or p.shape[1:] != (5, 32, 32, 3)
        or base.shape != (len(p), 2)
    ):
        raise ValueError("panel")
    costs = []
    coefficients = []
    sizes = 0
    for block in (slice(0, 1), slice(1, None)):
        rows = []
        alpha = []
        for x, y, z in zip(p[:, block], q[:, block], t[:, block], strict=True):
            w, error, steps = optimum(x, y, z)
            unchanged = np.sum((x.astype(np.int64) - z) ** 2)
            scores = 1 / (1 + np.array([unchanged, error]) / (x.size * 255**2 * 0.0025))
            rows.append(scores)
            alpha.append((w.numerator, w.denominator))
            sizes += steps
        costs.append(np.stack(rows))
        coefficients.append(np.asarray(alpha))
    values = []
    for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
        all_scores = np.column_stack((base, costs[0][:, i], costs[1][:, j]))
        reward = all_scores.mean(1) / 2 + all_scores.min(1) / 2 - (4 + i + j) / 128
        values.append(np.exp(-4 * reward))
    return np.column_stack(values).min(1), np.stack(coefficients, 1), sizes
