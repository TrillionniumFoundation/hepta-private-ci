"""Opt-in numerical proposal for the fixed Q24 Pen head in q24_head.py.

The quick path returns the same rounded head only when integer inequalities prove
all 490 entries. It does not produce exact rational parameters or authorize use.
"""

from math import isqrt
from typing import NamedTuple

import numpy as np

if __package__:
    from . import q24_head as q
else:
    import q24_head as q


class Result(NamedTuple):
    head: dict
    mode: str
    reason: str


_FACTOR = 1 << 16
_GRID = 1 << 36


def _ceil_root(n):
    r = isqrt(n)
    return r + int(r * r < n)


def _normal(record, expected, count):
    # Retain the original generation, semantic and canonical moment checks.
    q.need((q.Q, q.WIDTH, q.ACTIONS, q.D) == (1 << 24, 48, 10, 49), "v1 shape")
    q.need(expected["encoder_digest"] == q.ENCODER and
           expected["target_units_digest"] == q.digest(b"pen:one-hot:q24:non-operative-action-slots") and
           expected["normalization_digest"] == q.digest(b"phase-as-is:lossless-multiply-2^24") and
           expected["objective_digest"] == q.digest(b"unit-weight-squared-error") and
           expected["prior_digest"] == q.digest(b"zero-prior;lambda=1;bias=unregularized"),
           "declared law")
    gram, rhs = q.read_moments(record, expected, count)
    a = np.array(gram, dtype=object).reshape(49, 49)
    for i in range(48):
        a[i, i] += q.Q ** 2
    b = q.Q * np.array(rhs, dtype=object).reshape(10, 49).T
    return a, b


def _lower_bound(center, h):
    # Floating point proposes a factor only. An exact symmetric residual bounds
    # the smallest eigenvalue of center / h strictly above 1/4.
    half = np.asarray(center, dtype=np.float64) / float(h) - 0.5 * np.eye(48)
    scaled = np.rint(np.linalg.cholesky(half) * _FACTOR)
    if not np.isfinite(scaled).all() or np.max(np.abs(scaled)) > 1 << 28:
        return False
    f = scaled.astype(np.int64)
    # At most 48 terms of size 2^56, safe in signed int64. Convert each exact
    # product sum to a Python integer before applying the large denominator.
    error = center * _FACTOR**2 - (f @ f.T).astype(object) * h
    for i in range(48):
        error[i, i] -= h * _FACTOR**2 // 2
    return 4 * max(np.abs(error).sum(axis=1)) < h * _FACTOR**2


def _propose(a, b):
    t = a[-1, -1]
    h = t * q.Q**2
    u = a[:-1, -1]
    center = t * a[:-1, :-1] - np.outer(u, u)
    if not _lower_bound(center, h):
        return None, "center-bound"

    # One factorization for all ten RHS. Only the integer grid point from this
    # solve is used in the proof. Its proximity is never assumed.
    solution = np.linalg.solve(np.asarray(a, dtype=np.float64) / q.Q**2,
                               np.asarray(b, dtype=np.float64) / q.Q**2)
    proposal = np.rint(solution * _GRID)
    if not np.isfinite(proposal).all() or np.max(np.abs(proposal)) >= 1 << 62:
        return None, "grid-range"
    z = proposal.astype(np.int64).astype(object)
    residual = b * _GRID - a @ z
    norm_u = _ceil_root(sum(x * x for x in u))
    params = []
    for column in range(10):
        r = residual[:, column]
        weight = 4 * _ceil_root(sum((t * e - s * r[-1])**2
                                    for e, s in zip(r[:-1], u, strict=True)))
        bias = h * abs(r[-1]) + norm_u * weight
        values = []
        for i, value in enumerate(z[:, column]):
            nearest = q.nearest_even(value, _GRID)
            bound = t * weight if i < 48 else bias
            if (_GRID - 2 * abs(value - nearest * _GRID)) * t * h <= 2 * bound:
                return None, "rounding-bound"
            values.append(nearest)
        params.append(values)
    return params, "strict-rounding"


def candidate(cell, record, expected, sample_count, *, mode="exact"):
    """Return Result(head, mode, reason). The caller pins contract and count.

    Use mode="try-certified" to request a proposal. If a numerical certificate
    cannot be established, the entire original integer routine runs instead.
    Input and contract errors still raise. No state or permissions are changed.
    """
    if mode == "exact":
        return Result(q.candidate(cell, record, expected, sample_count), "exact", "requested")
    q.need(mode == "try-certified", "unknown Q24 solve mode")
    a, b = _normal(record, expected, sample_count)
    try:
        with np.errstate(all="raise"):
            params, reason = _propose(a, b)
    except (np.linalg.LinAlgError, FloatingPointError, OverflowError):
        params, reason = None, "numerical-proposal"
    if params is None:
        result = q.candidate(cell, record, expected, sample_count)
        return Result(result, "exact-fallback", reason)
    return Result(q.head(cell, params), "certified", reason)
