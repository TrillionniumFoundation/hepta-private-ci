"""Research-only two-axis, float64 attention with a per-score-tile bound.

All keys remain in the softmax. This bounds individual score/weight tile
elements, not total KV, output, BLAS workspace, allocations, or process RSS.
Online reduction is equivalent over real arithmetic, not bit-identical F64.
"""
from __future__ import annotations

import math
import numpy as np

MAX_SCORES = 2 ** 20


def _online_update(m, mass, numerator, scores, values):
    """Merge one key tile, including rows with no legal key in that tile.

    A wholly masked prefix leaves (-inf, 0, 0) unchanged. Never evaluate
    -inf - (-inf). The state is an unnormalised stable softmax numerator.
    """
    new_m = np.maximum(m, scores.max(axis=1))
    scale = np.zeros_like(m)
    old_active = np.isfinite(m)
    scale[old_active] = np.exp(m[old_active] - new_m[old_active])
    weights = np.zeros_like(scores)
    active = np.isfinite(new_m)
    weights[active] = np.exp(scores[active] - new_m[active, None])
    new_mass = scale * mass + weights.sum(axis=1)
    new_numerator = scale[:, None] * numerator + weights @ values
    return new_m, new_mass, new_numerator


def attend(q, k, v, causal, *, max_scores=MAX_SCORES, observer=None):
    """Drop-in attention, for nonempty finite float64 Q/K/V matrices.

    Causal queries occupy the last len(q) positions in K, matching the official
    per-loop cache. observer, when present, sees only actual score-tile metadata.
    It is qualification instrumentation, not a memory allocator hook.
    """
    if type(max_scores) is not int or max_scores < 1:
        raise ValueError("max_scores must be a positive integer")
    if type(causal) is not bool:
        raise ValueError("causal must be bool")
    if any(not isinstance(x, np.ndarray) or x.ndim != 2 or x.dtype != np.float64
           for x in (q, k, v)):
        raise ValueError("Q/K/V must be float64 matrices")
    if (min(q.shape) < 1 or min(k.shape) < 1 or min(v.shape) < 1
            or q.shape[1] != k.shape[1] or len(k) != len(v)
            or (causal and len(q) > len(k))):
        raise ValueError("incompatible nonempty attention shapes")
    if not all(np.isfinite(x).all() for x in (q, k, v)):
        raise ValueError("Q/K/V must be finite")

    query_rows = min(len(q), max(1, math.isqrt(max_scores)))
    key_cols = max(1, max_scores // query_rows)
    out = np.empty((len(q), v.shape[1]), dtype=np.float64)
    denominator = np.sqrt(q.shape[1])
    offset = len(k) - len(q)
    for start in range(0, len(q), query_rows):
        stop = min(start + query_rows, len(q))
        nr = stop - start
        m = np.full(nr, -np.inf, dtype=np.float64)
        mass = np.zeros(nr, dtype=np.float64)
        numerator = np.zeros((nr, v.shape[1]), dtype=np.float64)
        positions = offset + np.arange(start, stop)
        for left in range(0, len(k), key_cols):
            right = min(left + key_cols, len(k))
            scores = q[start:stop] @ k[left:right].T
            scores /= denominator
            if not np.isfinite(scores).all():
                raise ValueError("nonfinite attention dot product")
            if causal:
                scores[np.arange(left, right)[None, :] > positions[:, None]] = -np.inf
            if observer is not None:
                observer({"query_start": start, "key_start": left,
                          "shape": list(scores.shape), "nbytes": scores.nbytes,
                          "fully_masked_rows": int(np.isneginf(scores).all(axis=1).sum())})
            m, mass, numerator = _online_update(m, mass, numerator, scores, v[left:right])
        if not np.isfinite(mass).all() or np.any(mass <= 0):
            raise ValueError("attention row has no finite legal key")
        out[start:stop] = numerator / mass[:, None]
    if not np.isfinite(out).all():
        raise ValueError("nonfinite attention output")
    return out
