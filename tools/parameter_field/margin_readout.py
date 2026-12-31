"""Finite minimum-change hard-target readout projection.

The projection is classical constrained optimization. An existing field and
fixed hidden features are required. Diagnostics are ordinary float64 values.
"""
import hashlib
import math
import numpy as np


def _real(value, ndim, name):
    original = np.asarray(value)
    if (original.ndim != ndim or not np.issubdtype(original.dtype, np.number)
            or np.iscomplexobj(original)):
        raise ValueError(name + " must be a real array with the required dimension")
    result = np.asarray(original, dtype=np.float64)
    if not np.isfinite(result).all():
        raise ValueError(name + " must be finite")
    return result


def _freeze(a):
    result = np.array(a, dtype=np.float64, copy=True, order="C")
    result.flags.writeable = False
    return result


def _positive(value, name):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be positive and finite")
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(name + " must be positive and finite") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError(name + " must be positive and finite")
    return value


def _norm(a):
    scale = float(np.max(np.abs(a))) if a.size else 0.0
    if scale == 0:
        return 0.0
    value = scale*float(np.sqrt(np.sum((a/scale)**2)))
    if not math.isfinite(value):
        raise ValueError("norm is not representable")
    return value


def field_identity(field):
    w = _real(field, 2, "field")
    shape = (str(w.shape[0]) + ":" + str(w.shape[1]) + ":f64le:").encode("ascii")
    return hashlib.sha256(shape+np.asarray(w, dtype="<f8").tobytes(order="C")).hexdigest()


def _margin(scores, target, requested):
    other = np.arange(scores.size) != target
    with np.errstate(over="ignore", invalid="ignore"):
        actual = float(np.min(scores[target]-scores[other]))
    if not math.isfinite(actual):
        raise ValueError("margin diagnostic is not finite")
    if actual < requested*(1.0-1e-10):
        raise ValueError("requested margin is not resolved at this numerical scale")
    return actual


def project_target_margin(scores, target, margin):
    """Minimum Euclidean score change satisfying all target margins."""
    s = _real(scores, 1, "scores")
    if s.size < 2:
        raise ValueError("at least two scores are required")
    if (not isinstance(target, (int, np.integer)) or isinstance(target, (bool, np.bool_))
            or not 0 <= target < s.size):
        raise ValueError("invalid target index")
    target = int(target)
    margin = _positive(margin, "margin")
    other = np.arange(s.size) != target
    with np.errstate(over="ignore", invalid="ignore"):
        differences = s[other]-s[target]
    if np.isfinite(differences).all():
        scale = max(1.0, float(np.abs(differences).max()), margin)
        gaps = differences/scale+margin/scale
    else:
        scale = max(1.0, float(np.abs(s).max()), margin)
        gaps = s[other]/scale-s[target]/scale+margin/scale
    tau = 0.0
    active = 0
    total = 0.0
    compensation = 0.0
    for gap in np.sort(gaps)[::-1]:
        if gap <= tau:
            break
        term = float(gap)-compensation
        following = total+term
        compensation = (following-total)-term
        total = following
        active += 1
        tau = total/(active+1)
    scaled_delta = np.zeros_like(s)
    scaled_delta[target] = tau
    scaled_delta[other] = -np.maximum(gaps-tau, 0.0)
    scaled_delta -= scaled_delta.mean()
    delta = scale*scaled_delta
    updated = s+delta
    if not np.isfinite(delta).all() or not np.isfinite(updated).all():
        raise ValueError("projected scores are not representable")
    actual = _margin(updated, target, margin)
    return _freeze(delta), {
        "target": target, "requested_margin": margin,
        "active_competitors": active, "score_scale": scale,
        "scaled_active_set_residual": tau-float(np.maximum(gaps-tau, 0.0).sum()),
        "observed_projected_margin": actual,
        "observed_margin_violation": max(0.0, margin-actual),
        "gauge_sum": float(delta.sum()), "float64_diagnostics_only": True,
    }


def minimum_margin_patch(field, hidden, target, margin, *, protected_basis=None,
                         max_update_norm=None):
    """Minimum Frobenius patch, as left[:,None]*right, in real arithmetic.

    Q defines a protected column span. A complete QR resolves its complement;
    full-dimensional protection is handled exactly as a no-edit condition.
    The materialized F64 candidate is checked. Other storage formats require
    their own consumer validation. Both requested and materialized F64 changes
    must obey the norm budget. Protection is also checked on the stored weight
    difference, avoiding cancellation between large parent/candidate scores.
    No live model is changed by this function.
    """
    w = _real(field, 2, "field")
    h = _real(hidden, 1, "hidden")
    if w.shape[0] < 2 or w.shape[1] < 1 or h.shape != (w.shape[1],):
        raise ValueError("field and hidden dimensions disagree")
    q = np.empty((h.size, 0)) if protected_basis is None else _real(protected_basis, 2, "protected basis")
    if q.shape[0] != h.size or q.shape[1] > h.size:
        raise ValueError("protected basis dimensions disagree")
    orthogonality = _norm(q.T @ q-np.eye(q.shape[1]))
    if orthogonality > 1e-10:
        raise ValueError("protected basis must have orthonormal columns")
    budget = None if max_update_norm is None else _positive(max_update_norm, "update budget")
    scores = w @ h
    delta, projection = project_target_margin(scores, target, margin)
    if q.shape[1] == h.size:
        p = np.zeros_like(h)
    elif q.shape[1] == 0:
        p = h.copy()
    else:
        full_q, _ = np.linalg.qr(q, mode="complete")
        complement = full_q[:, q.shape[1]:]
        p = complement @ (complement.T @ h)
    rho = _norm(p)
    h_norm = _norm(h)
    if not np.any(delta):
        left = np.zeros_like(delta)
        right = np.zeros_like(h)
        update_norm = 0.0
    else:
        if rho <= 1e-12*max(h_norm, np.finfo(float).tiny):
            raise ValueError("no numerically resolved feature direction outside the protected span")
        right = p/rho
        left = delta/rho
        if not np.isfinite(right).all() or not np.isfinite(left).all():
            raise ValueError("patch factors are not representable")
        update_norm = _norm(left)*_norm(right)
        if not math.isfinite(update_norm):
            raise ValueError("update norm is not representable")
        if budget is not None and update_norm > budget:
            raise ValueError("minimum edit exceeds the supplied update budget")
    with np.errstate(over="ignore", invalid="ignore"):
        candidate = w+left[:, None]*right[None, :]
    if not np.isfinite(candidate).all():
        raise ValueError("materialized candidate is not finite")
    actual = _margin(candidate @ h, int(target), float(margin))
    with np.errstate(over="ignore", invalid="ignore"):
        materialized_delta = candidate-w
    actual_update_norm = _norm(materialized_delta)
    if budget is not None and actual_update_norm > budget:
        raise ValueError("materialized edit exceeds the supplied update budget")
    protected_drift = _norm(candidate @ q-w @ q)
    with np.errstate(over="ignore", invalid="ignore"):
        actual_protected_change = materialized_delta @ q
        requested_protected_change = left[:, None]*(right @ q)[None, :]
    actual_protected_norm = _norm(actual_protected_change)
    requested_protected_norm = _norm(requested_protected_change)
    protection_tolerance = 1e-8*max(_norm(delta), np.finfo(float).tiny)
    if max(actual_protected_norm, requested_protected_norm) > protection_tolerance:
        raise ValueError("original-space protection is numerically unresolved")
    return _freeze(left), _freeze(right), {
        **projection,
        "base_field_sha256": field_identity(w), "field_shape": list(w.shape),
        "protected_basis_columns": q.shape[1],
        "protected_basis_orthogonality_residual": orthogonality,
        "resolved_feature_norm": rho, "original_feature_norm": h_norm,
        "requested_update_frobenius_norm": update_norm,
        "materialized_update_frobenius_norm": actual_update_norm,
        "update_frobenius_norm": actual_update_norm,
        "materialized_f64_protected_score_drift_fro": protected_drift,
        "materialized_protected_parameter_change_norm": actual_protected_norm,
        "requested_protected_parameter_change_norm": requested_protected_norm,
        "protection_numerical_tolerance": protection_tolerance,
        "materialized_f64_margin": actual,
        "materialized_f64_margin_violation": max(0.0, float(margin)-actual),
        "factor_numeric_bytes": left.nbytes+right.nbytes,
        "dense_update_numeric_bytes": w.nbytes,
        "dense_materialization_included": True,
        "backbone_recovery_claimed": False, "unseen_input_retention_claimed": False,
    }


def apply_margin_patch(field, left, right, *, expected_field_sha256):
    """Materialize an F64 candidate only on the exact named parent field."""
    w = _real(field, 2, "field")
    u = _real(left, 1, "left factor")
    v = _real(right, 1, "right factor")
    if u.shape != (w.shape[0],) or v.shape != (w.shape[1],):
        raise ValueError("patch dimensions disagree")
    if field_identity(w) != expected_field_sha256:
        raise ValueError("patch base field identity mismatch")
    with np.errstate(over="ignore", invalid="ignore"):
        result = w+u[:, None]*v[None, :]
    if not np.isfinite(result).all():
        raise ValueError("materialized candidate is not finite")
    return _freeze(result)
