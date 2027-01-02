"""Explicit, protected linear weight edits; no gradient or example fitting."""

import hashlib

import numpy as np


def _maximum_abs(value):
    if not np.all(np.isfinite(value)):
        raise ValueError("numerically unstable edit arithmetic: nonfinite value")
    return float(np.max(np.abs(value))) if value.size else 0.0


def _frobenius(value):
    scale = _maximum_abs(value)
    # Squaring unscaled finite weights can overflow and create an infinite budget.
    result = float(scale * np.linalg.norm(value / scale)) if scale else 0.0
    if not np.isfinite(result):
        raise ValueError("numerically unstable edit arithmetic: norm overflow")
    return result


def _errors(candidate, w, k, v, a):
    return (_maximum_abs(candidate @ k - v),
            _maximum_abs((candidate - w) @ a) if a.shape[1] else 0.0)


def apply(W, K, V, A, *, tolerance=1e-7, dtype=np.float32):
    """Return a separate W_new with W_new K=V and (W_new-W)A=0.

    Columns of A are protected feature keys. Columns of K are explicitly
    specified new feature keys. All equalities are checked after quantization;
    infeasible or numerically unstable requests leave caller storage untouched
    and raise ValueError. Projected directions below roundoff relative to the
    original keys are not inverted. A request already within tolerance uses
    zero edit before the same quantization checks.
    This is an exact-constraint local solve, separately labelled from direct
    analytic field construction. It does not optimize targets from data.
    """
    if any(np.iscomplexobj(x) for x in (W, K, V, A)):
        raise ValueError("real-valued edit matrices required")
    w, k, v, a = [np.array(x, dtype=np.float64, copy=True) for x in (W,K,V,A)]
    if (w.ndim != 2 or k.ndim != 2 or v.ndim != 2 or a.ndim != 2
            or not all(w.shape)
            or k.shape[0] != w.shape[1] or a.shape[0] != w.shape[1]
            or v.shape != (w.shape[0], k.shape[1]) or not k.shape[1]
            or not all(np.all(np.isfinite(x)) for x in (w,k,v,a))):
        raise ValueError("finite compatible linear edit matrices required")
    if not 0 < tolerance < .01 or max(w.shape) > 4096:
        raise ValueError("bounded edit size and tolerance required")
    if np.dtype(dtype) not in (np.dtype(np.float32),np.dtype(np.float64)):
        raise ValueError("explicit float32 or float64 output required")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            target_budget = tolerance * (1 + _maximum_abs(v))
            retention_budget = tolerance * (1 + _frobenius(w))
            anchor_scale = _maximum_abs(a)
            anchors = a / anchor_scale if anchor_scale else a
            _, singular, vh = np.linalg.svd(anchors.T, full_matrices=True)
            cutoff = (np.finfo(float).eps * max(a.shape, default=1)
                      * (singular[0] if len(singular) else 1))
            rank = int(np.count_nonzero(singular > cutoff))
            null = vh[rank:].T
            residual = v - w @ k
            if _maximum_abs(residual) <= target_budget:
                ideal = w
            else:
                key_scale = _maximum_abs(k)
                if not null.shape[1] or not key_scale:
                    raise ValueError("incompatible edit and protection constraints")
                normalized_keys = k / key_scale
                free = null.T @ normalized_keys
                u, values, vt = np.linalg.svd(free, full_matrices=False)
                _maximum_abs(values)
                # Use the ORIGINAL key scale, not the norm of projection noise.
                cutoff = (np.finfo(float).eps * max(k.shape)
                          * _frobenius(normalized_keys))
                keep = values > cutoff
                reachable = residual @ vt[keep].T @ vt[keep]
                if _maximum_abs(residual - reachable) > target_budget:
                    relative_cutoff = (np.finfo(float).eps * max(free.shape)
                                       * (values[0] if len(values) else 1))
                    relative_keep = values > relative_cutoff
                    raw_reachable = residual @ vt[relative_keep].T @ vt[relative_keep]
                    if _maximum_abs(residual - raw_reachable) > target_budget:
                        raise ValueError("incompatible edit and protection constraints")
                    raise ValueError("numerically unstable projected edit constraints")
                delta = ((residual @ vt[keep].T) / values[keep]) @ u[:, keep].T @ null.T
                delta /= key_scale
                ideal = w + delta
            feasibility, preservation = _errors(ideal, w, k, v, a)
            if feasibility > target_budget or preservation > retention_budget:
                raise ValueError("incompatible edit and protection constraints")
            candidate = ideal.astype(dtype)
            quantized = candidate.astype(np.float64)
            _maximum_abs(candidate)
            target_error, retention_error = _errors(quantized, w, k, v, a)
            if target_error > target_budget or retention_error > retention_budget:
                raise ValueError("quantized edit exceeds the declared error budget")
            delta_norm = _frobenius(quantized - w)
    except (FloatingPointError, np.linalg.LinAlgError) as error:
        raise ValueError("numerically unstable edit arithmetic") from error
    receipt = dict(schema="hepta.hcsn.protected-head-edit.v1",
                   method="explicit constrained linear solve; targets supplied, never optimized",
                   uses_labels=False, gradient_steps=0, optimizer_steps=0,
                   protected_rank=rank, editable_dimensions=int(null.shape[1]),
                   target_residual=target_error, retention_residual=retention_error,
                   delta_frobenius=delta_norm,
                   changed_coefficients=int(np.count_nonzero(quantized-w)),
                   parent_sha256=hashlib.sha256(np.asarray(W).tobytes()).hexdigest(),
                   candidate_sha256=hashlib.sha256(candidate.tobytes()).hexdigest())
    return candidate, receipt
