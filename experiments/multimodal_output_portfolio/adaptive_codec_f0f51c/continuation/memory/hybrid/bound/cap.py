"""Positive difference of two reciprocal quadratic scores on a common motion ball."""

import numpy as np

A = 255.0**2 * 0.0025


def improve(q, diff):
    b = A + q
    z = np.maximum(diff, 0.0)
    return (A / b) * (z / (b + z))


def cap(a2, l2, k, radius, iterations=50, area=None):
    """u=anchor-alternative and g=alternative-incumbent, normalized inner products."""
    a2, l2, k, d = np.broadcast_arrays(
        *[np.asarray(z, dtype=float) for z in (a2, l2, k, radius)]
    )
    if (
        not np.isfinite(a2 + l2 + k + d).all()
        or min(a2.min(), l2.min(), d.min()) < 0
        or (k**2 > a2 * l2 + 1e-12 * np.maximum(a2 * l2, 1)).any()
    ):
        raise ValueError("unrealizable geometry")
    if area is None:
        area = np.sqrt(np.maximum(a2 * l2 - k * k, 0))
    a = np.sqrt(a2)
    length = np.sqrt(l2)
    floor = np.maximum(a - d, 0) ** 2
    end = (a + d) ** 2
    peak = np.clip(
        a2
        + 2 * d * np.divide(k, length, out=np.zeros_like(k), where=length > 0)
        + d * d,
        floor,
        end,
    )
    # For a zero gap all directions are identical. No movement fixes the evaluation point.
    peak = np.where((l2 == 0) | (d == 0), floor, peak)
    a_safe = np.where(a2 > 0, a2, 1.0)
    diff_peak = l2 + 2 * (k + length * d)

    def objective(q):
        r = np.sqrt(q)
        t = (q + a2 - d * d) / 2
        unconstrained = (r * k >= t * length) | (a2 == 0)
        geom = np.sqrt(np.maximum((q - (a - d) ** 2) * (end - q), 0)) / 2
        h = np.where(unconstrained, r * length, (k * t + area * geom) / a_safe)
        h = np.where(q == peak, k + length * d, h)
        # D'=2h'. Multiply by a nonnegative denominator to avoid dividing by the cap radius.
        dp = np.where(unconstrained, length, k * geom + area * (a2 - t))
        den = np.where(unconstrained, r, a_safe * geom)
        return l2 + 2 * h, dp, den

    lo, hi = floor.copy(), peak.copy()
    for _ in range(iterations):
        mid = lo + (hi - lo) / 2
        diff, num, den = objective(mid)
        b = A + mid
        up = (diff <= 0) | (num * b * b > diff * (2 * b + diff) * den)
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    left = objective(lo)[0]
    right = objective(hi)[0]
    point = np.maximum(improve(lo, left), improve(hi, right))
    upper = np.maximum(improve(lo, right), point)
    same = (l2 == 0) | (diff_peak <= 0)
    return np.where(same, 0, point), np.where(same, 0, upper)


def moments(anchor, chosen, alternatives):
    """Byte-exact Gram products, with a 64-bit determinant before normalization."""
    n = len(anchor)
    x = anchor.reshape(n, -1).astype(np.int64)
    s = chosen.reshape(n, -1).astype(np.int64)
    j = alternatives.reshape(n, 4, -1).astype(np.int64)
    size = x.shape[1]
    if size > 15360 or any(z.dtype != np.uint8 for z in (anchor, chosen, alternatives)):
        raise ValueError("unsupported sample")
    u = x[:, None] - j
    g = j - s[:, None]
    aa = (u * u).sum(2)
    gg = (g * g).sum(2)
    ug = (u * g).sum(2)
    area = aa * gg - ug * ug
    if (area < 0).any():
        raise ArithmeticError("negative determinant")
    return aa / size, gg / size, ug / size, np.sqrt(area.astype(float)) / size


def bounds(values, radius):
    a2, l2, k, area = values
    low, high = cap(a2, l2, k, radius[:, None], area=area)
    old = improve(np.zeros_like(k), l2 + 2 * (k + np.sqrt(l2) * radius[:, None]))
    if (high > old + 2e-10).any():
        raise ArithmeticError("coarse bound")
    return low, high, old
