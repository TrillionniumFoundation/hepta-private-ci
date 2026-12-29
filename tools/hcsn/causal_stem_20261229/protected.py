"""CPU compilation of raw linear readout edits under finite key protection.

A key is the actual input to the affine head (append 1 for an editable bias).
Inputs H and K are rounded to the deployment float32 profile before solving.
Targets are raw logits in output order. We never infer a common logit offset.
This routine returns a candidate. It has no authority to change a live model.
"""
import math
import numbers

import numpy as np


def _real_matrix(value, name, *, empty=False):
    a = np.asarray(value)
    if (a.ndim != 2 or not a.shape[1] or (not empty and not len(a))
            or a.dtype.kind not in "iuf" or not np.isfinite(a).all()):
        raise ValueError(f"{name} must be a finite real matrix with valid shape")
    return a


def _normalize_rows(a):
    # Scaling equations preserves exact constraints. It prevents feature units
    # alone from demoting a protected row below the rank cutoff.
    scale = np.linalg.norm(a, axis=1, keepdims=True)
    scale[scale == 0] = 1.0
    return a / scale, scale


def _check(observed, expected, tol, name):
    diff = np.abs(observed.astype(np.float64) - expected.astype(np.float64))
    peak = float(diff.max(initial=0))
    if not np.isfinite(diff).all() or np.any(diff > tol * (1.0 + np.abs(expected))):
        raise ValueError(f"{name} misses tolerance (max abs {peak:.9g})")
    return peak


def edit(W, H, Y, K, *, max_norm):
    """Return (float32 candidate, diagnostics) or raise ValueError.

    W: float32 [v,d], H: [n,d], Y: [n,v], K: [p,d], including p=0.
    Solve H delta.T = Y - H W.T, K delta.T = 0 with minimum Frobenius
    norm in the admitted numerical subspace. Check the *stored* change
    against max_norm, then replay FP32 matrix and vector multiplication.
    These checks cover only the supplied frozen keys and NumPy CPU profile.
    """
    w = _real_matrix(W, "W")
    h = _real_matrix(H, "H")
    y = _real_matrix(Y, "Y")
    k = _real_matrix(K, "K", empty=True)
    if w.dtype != np.float32:
        raise ValueError("W must be float32")
    if not (h.shape[1] == w.shape[1] == k.shape[1] and y.shape == (len(h), len(w))):
        raise ValueError("incompatible readout, key or target shapes")
    if (isinstance(max_norm, (bool, np.bool_)) or not isinstance(max_norm, numbers.Real)
            or not math.isfinite(max_norm) or max_norm < 0):
        raise ValueError("max_norm must be a finite nonnegative number")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            return _compile(w, h.astype(np.float32), y.astype(np.float64),
                            k.astype(np.float32), float(max_norm))
    except (FloatingPointError, OverflowError, np.linalg.LinAlgError) as e:
        raise ValueError("unrepresentable or numerically invalid edit") from e


def _compile(w, hf, y, kf, budget):
    h, k, w0 = (a.astype(np.float64) for a in (hf, kf, w))
    hn, row_scale = _normalize_rows(h)
    kn, _ = _normalize_rows(k)
    # The cutoff uses a unit reference even when the protected subspace
    # consumes all edit directions. A purely relative cutoff on the projected
    # keys would be unsafe when those consist only of cancellation noise.
    floor = 32 * np.finfo(np.float64).eps * max(len(h), len(k), w.shape[1])
    if len(k):
        _, sk, vkt = np.linalg.svd(kn, full_matrices=False)
        q = vkt[sk > floor * max(1.0, sk[0])]
    else:
        q = np.empty((0, w.shape[1]), dtype=np.float64)

    def project(a):
        if not len(q):
            return a
        if len(q) == w.shape[1]:
            return np.zeros_like(a)
        return a - (a @ q.T) @ q

    x = project(project(hn))
    u, sx, vt = np.linalg.svd(x, full_matrices=False)
    cutoff = floor * max(1.0, sx[0])
    rank = int(np.count_nonzero(sx > cutoff))
    residual = (y - h @ w0.T) / row_scale
    coeff = (u[:, :rank].T @ residual) / sx[:rank, None]
    delta = project(coeff.T @ vt[:rank])
    proposed = w0 + delta
    ideal_edit = _check(h @ proposed.T, y, 2e-8, "infeasible target")
    ideal_keep = _check(k @ proposed.T, k @ w0.T, 2e-8, "float64 retention")
    candidate = proposed.astype(np.float32)
    stored_norm = float(np.linalg.norm(candidate.astype(np.float64) - w0))
    if not math.isfinite(stored_norm) or stored_norm > budget:
        raise ValueError(f"stored update norm {stored_norm:.9g} exceeds budget {budget:.9g}")

    def replay(keys, weights, vector):
        if vector and len(keys):
            return np.stack([weights @ row for row in keys])
        return keys @ weights.T

    checks = {}
    for mode in ("batch", "single"):
        single = mode == "single"
        checks[mode] = {
            "target_max_abs": _check(replay(hf, candidate, single), y, 2e-5,
                                     f"float32 {mode} target"),
            "keep_max_abs": _check(replay(kf, candidate, single), replay(kf, w, single),
                                   2e-5, f"float32 {mode} retention"),
        }
    stats = {
        "width": w.shape[1], "outputs": len(w), "edit_rows": len(h), "keep_rows": len(k),
        "keep_rank": len(q), "projected_edit_rank": rank,
        "remaining_feature_dimensions": w.shape[1] - len(q) - rank,
        "projected_singular_cutoff": float(cutoff),
        "projected_smallest_kept": float(sx[rank - 1]) if rank else None,
        "condition_normalized_projected": float(sx[0] / sx[rank - 1]) if rank else None,
        "ideal_norm": float(np.linalg.norm(delta)), "stored_norm": stored_norm,
        "max_norm": budget, "changed_coefficients": int(np.count_nonzero(w != candidate)),
        "fp64_target_max_abs": ideal_edit, "fp64_keep_max_abs": ideal_keep,
        "fp32_replay": checks, "fp32_atol": 2e-5, "fp32_rtol": 2e-5,
    }
    return candidate, stats
