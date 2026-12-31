"""Explicit, protected linear weight edits; no gradient or example fitting."""

import hashlib

import numpy as np


def apply(W, K, V, A, *, tolerance=1e-7, dtype=np.float32):
    """Return a separate W_new with W_new K=V and (W_new-W)A=0.

    Columns of A are protected feature keys. Columns of K are explicitly
    specified new feature keys. All equalities are checked after quantization;
    infeasible requests leave caller storage untouched and raise ValueError.
    This is an exact-constraint local solve, separately labelled from direct
    analytic field construction. It does not optimize targets from data.
    """
    w, k, v, a = [np.array(x, dtype=np.float64, copy=True) for x in (W,K,V,A)]
    if (w.ndim != 2 or k.ndim != 2 or v.ndim != 2 or a.ndim != 2
            or k.shape[0] != w.shape[1] or a.shape[0] != w.shape[1]
            or v.shape != (w.shape[0], k.shape[1]) or not k.shape[1]
            or not all(np.all(np.isfinite(x)) for x in (w,k,v,a))):
        raise ValueError("finite compatible linear edit matrices required")
    if not 0 < tolerance < .01 or max(w.shape) > 4096:
        raise ValueError("bounded edit size and tolerance required")
    if np.dtype(dtype) not in (np.dtype(np.float32),np.dtype(np.float64)):
        raise ValueError("explicit float32 or float64 output required")
    _, singular, vh = np.linalg.svd(a.T, full_matrices=True)
    cutoff = np.finfo(float).eps*max(a.shape, default=1)*(singular[0] if len(singular) else 1)
    rank = int(np.count_nonzero(singular > cutoff))
    null = vh[rank:].T
    residual = v-w@k
    free = null.T@k
    delta = residual@np.linalg.pinv(free)@null.T if null.shape[1] else np.zeros_like(w)
    ideal = w+delta
    scale = 1+float(np.max(np.abs(v)))
    feasibility = float(np.max(np.abs(ideal@k-v)))
    preservation = float(np.max(np.abs(delta@a))) if a.shape[1] else 0.0
    if feasibility > tolerance*scale or preservation > tolerance*(1+float(np.linalg.norm(w))):
        raise ValueError("incompatible edit and protection constraints")
    candidate = ideal.astype(dtype)
    quantized = candidate.astype(np.float64)
    target_error = float(np.max(np.abs(quantized@k-v)))
    retention_error = float(np.max(np.abs((quantized-w)@a))) if a.shape[1] else 0.0
    if not np.all(np.isfinite(candidate)) or target_error > tolerance*scale or retention_error > tolerance*(1+float(np.linalg.norm(w))):
        raise ValueError("quantized edit exceeds the declared error budget")
    receipt = dict(schema="hepta.hcsn.protected-head-edit.v1",
                   method="explicit constrained linear solve; targets supplied, never optimized",
                   uses_labels=False, gradient_steps=0, optimizer_steps=0,
                   protected_rank=rank, editable_dimensions=int(null.shape[1]),
                   target_residual=target_error, retention_residual=retention_error,
                   delta_frobenius=float(np.linalg.norm(quantized-w)),
                   changed_coefficients=int(np.count_nonzero(quantized-w)),
                   parent_sha256=hashlib.sha256(np.asarray(W).tobytes()).hexdigest(),
                   candidate_sha256=hashlib.sha256(candidate.tobytes()).hexdigest())
    return candidate, receipt
