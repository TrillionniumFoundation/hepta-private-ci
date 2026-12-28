"""Bounded FP64 solve of explicit protected linear constraints, without fitting data."""

import numpy as np


def _array(value, name):
    if isinstance(value, (list, tuple)) and any(isinstance(x, (bool, np.bool_))
            for x in np.asarray(value, dtype=object).flat):
        raise ValueError(name + " contains boolean coordinates")
    a = np.asarray(value)
    if a.ndim != 2 or a.dtype.kind not in "fiu" or a.size > 32768:
        raise ValueError(name + " must be a bounded real matrix")
    a = np.array(a, dtype=np.float64, copy=True)
    if not np.isfinite(a).all() or np.max(np.abs(a), initial=0) > 1e12:
        raise ValueError(name + " must be finite with absolute values at most 1e12")
    return a


def solve_protected_edit(weights, protected_keys, new_keys, targets):
    """Return (delta or None, diagnostics), subject to actual FP64 residual gates.

    Columns are keys. For N spanning ker(K.T), X=N.T@H, R=T-W@H,
    feasibility is R=R@pinv(X)@X and the minimum-norm edit is R@pinv(X)@N.T.
    Numerical rank is explicitly limited by the original input scale.
    """
    w, k, h, t = [_array(v, n) for v, n in
                  zip((weights, protected_keys, new_keys, targets), ("weights", "protected", "new", "targets"))]
    m, d = w.shape
    if not 0 < m <= 16 or not 0 < d <= 128 or k.shape[0] != d or h.shape[0] != d or t.shape != (m, h.shape[1]):
        raise ValueError("inconsistent bounded constraint shapes")
    _, singular, vh = np.linalg.svd(k.T, full_matrices=True)
    old_cutoff = np.finfo(float).eps * max(k.shape, default=1) * max(float(singular[0]) if singular.size else 0, 1)
    rank = int(np.count_nonzero(singular > old_cutoff))
    n = vh[rank:].T
    x, residual = n.T @ h, t - w @ h
    u, s, v = np.linalg.svd(x, full_matrices=False)
    cutoff = np.finfo(float).eps * max(h.shape, default=1) * max(float(np.linalg.norm(h)), 1)
    keep = s > cutoff
    projected = (residual @ v[keep].T) @ v[keep]
    incompatibility = float(np.max(np.abs(residual - projected), initial=0))
    limit = 2e-11 + 2e-12 * float(np.max(np.abs(t), initial=0))
    info = dict(protected_rank=rank, available_dimension=d-rank,
                new_rank=int(keep.sum()), rank_cutoff=cutoff,
                incompatibility=incompatibility, acceptance_limit=limit,
                rule="R = R X^dagger X at declared numerical rank", accepted=False)
    if incompatibility > limit:
        info["reason"] = "incompatible_constraints"
        return None, info
    delta = ((residual @ v[keep].T) / s[keep]) @ u[:, keep].T @ n.T
    if not np.isfinite(delta).all():
        info["reason"] = "nonfinite_solution"
        return None, info
    info["protected_max_error"] = float(np.max(np.abs(delta @ k), initial=0))
    info["target_max_error"] = float(np.max(np.abs((w + delta) @ h - t), initial=0))
    info["accepted"] = max(info["protected_max_error"], info["target_max_error"]) <= limit
    info["reason"] = "accepted_with_fp64_tolerance" if info["accepted"] else "residual_gate"
    return (delta if info["accepted"] else None), info
