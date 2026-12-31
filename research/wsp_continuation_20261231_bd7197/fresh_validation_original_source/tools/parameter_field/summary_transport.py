"""Transport complete quadratic readout summaries across feature changes.

Identities are exact over real arithmetic; NumPy diagnostics are floating point
and refer only to their declared finite observation panel. No live model is
admitted, and no historical full-model weights are reconstructed.
"""
import hashlib
import math
import numpy as np

if __package__:
    from .mergeable_readout import Summary, _compress, _freeze, _matrix, _norm2, _validate, leaf
else:
    from mergeable_readout import Summary, _compress, _freeze, _matrix, _norm2, _validate, leaf


def _positive(value, name):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be positive and finite")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(name + " must be positive and finite") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError(name + " must be positive and finite")
    return value


def _centered(value, shape, name):
    a = _matrix(value, name)
    if a.shape != shape:
        raise ValueError(name + " dimension mismatch")
    if not np.all(np.abs(a.mean(axis=0)) <= 1e-10):
        raise ValueError(name + " must use the centered output gauge")
    return a


def transport(summary, transform, *, source_coordinate_id, target_coordinate_id):
    """Represent H_new = H_old @ transform using the old summary alone.

    The caller must establish that feature relation on the original rows.
    Coordinate strings declare compatibility; they do not prove the relation.
    Identities should bind model, features, targets, vocabulary and reset rules.
    """
    r, rhs, ids, old_residual = _validate(summary)
    t = _matrix(transform, "feature transform")
    if summary.coordinate_id != source_coordinate_id:
        raise ValueError("stale source coordinate identity")
    if (not isinstance(target_coordinate_id, str) or not target_coordinate_id
            or target_coordinate_id == source_coordinate_id):
        raise ValueError("a new target coordinate identity is required")
    if t.shape[0] != r.shape[1] or t.shape[1] < 1:
        raise ValueError("feature transform dimension mismatch")
    with np.errstate(over="ignore", invalid="ignore"):
        mapped = r @ t
    if not np.isfinite(mapped).all():
        raise ValueError("nonfinite transformed factor")
    new_r, new_rhs, lost_rhs = _compress(mapped, rhs)
    # Preserve the existing ABI and original observation identities on expansion.
    missing = min(len(ids), t.shape[1]) - new_r.shape[0]
    if missing < 0:
        raise ValueError("invalid compressed row count")
    if missing:
        new_r = np.pad(new_r, ((0, missing), (0, 0)))
        new_rhs = np.pad(new_rhs, ((0, missing), (0, 0)))
    residual = math.fsum((old_residual, lost_rhs))
    if not math.isfinite(residual):
        raise ValueError("nonfinite transported residual")
    result = Summary(_freeze(new_r), _freeze(new_rhs), residual, ids, target_coordinate_id)
    _validate(result)
    digest = hashlib.sha256(np.asarray(t, dtype="<f8").tobytes(order="C")).hexdigest()
    return result, {
        "source_coordinate_id": source_coordinate_id,
        "target_coordinate_id": target_coordinate_id,
        "transform_shape": list(t.shape), "transform_f64le_sha256": digest,
        "original_rows": len(ids), "zero_padding_rows": missing,
        "added_orthogonal_residual_squared": lost_rhs,
        "exact_relation_is_caller_obligation": True,
        "numeric_payload_bytes": int(new_r.nbytes + new_rhs.nbytes + 8),
    }


def augmented_leaf(hidden, drift_left, targets, row_ids, coordinate_id):
    """Compress joint [H,U] rows; old H-only summaries lack cross-statistics."""
    h = _matrix(hidden, "hidden")
    u = _matrix(drift_left, "drift left factor")
    if u.shape[0] != h.shape[0] or u.shape[1] < 1:
        raise ValueError("drift and hidden row mismatch")
    return leaf(np.column_stack((h, u)), targets, row_ids, coordinate_id)


def transport_augmented(summary, base_transform, drift_right, *,
                        source_coordinate_id, target_coordinate_id):
    """Represent H_new=H@T+U@V.T from [H,U]; V is (new_features, rank)."""
    t = _matrix(base_transform, "base transform")
    v = _matrix(drift_right, "drift right factor")
    if v.shape[0] != t.shape[1] or v.shape[1] < 1:
        raise ValueError("drift right dimension mismatch")
    return transport(summary, np.vstack((t, v.T)),
                     source_coordinate_id=source_coordinate_id,
                     target_coordinate_id=target_coordinate_id)


def ridge_recover(summary, ridge, prior=None):
    """Solve the centered quadratic plus positive ridge, using a stacked solve.

    Field orientation is outputs by features. Prior and solution use the
    centered output gauge. Weights must be applied to rows before compression.
    """
    r, rhs, _, residual = _validate(summary)
    lam = _positive(ridge, "ridge")
    shape = (rhs.shape[1], r.shape[1])
    before = np.zeros(shape) if prior is None else _centered(prior, shape, "prior")
    design = np.vstack((r, math.sqrt(lam) * np.eye(r.shape[1])))
    target = np.vstack((rhs-r @ before.T, np.zeros((r.shape[1], rhs.shape[1]))))
    if not np.isfinite(design).all() or not np.isfinite(target).all():
        raise ValueError("nonfinite augmented ridge system")
    # Column equilibration prevents a large feature unit from discarding an
    # independent small feature under the default relative SVD threshold.
    maxima = np.max(np.abs(design), axis=0)
    scales = maxima*np.linalg.norm(design/maxima, axis=0)
    if not np.isfinite(scales).all() or np.any(scales <= 0):
        raise ValueError("ridge column scales are not representable")
    normalized_delta, _, rank, singular = np.linalg.lstsq(design/scales, target, rcond=None)
    if rank != r.shape[1]:
        raise ValueError("ridge system loses numerical rank after equilibration")
    delta = normalized_delta/scales[:, None]
    result = before + delta.T
    result -= result.mean(axis=0, keepdims=True)
    if not np.isfinite(result).all():
        raise ValueError("nonfinite ridge solution")
    fit = r @ result.T - rhs
    gradient = (r.T @ fit).T + lam * (result-before)
    value = 0.5 * math.fsum((residual, _norm2(fit), lam * _norm2(result-before)))
    stationarity = float(np.linalg.norm(gradient))
    if not math.isfinite(value) or not math.isfinite(stationarity):
        raise ValueError("nonfinite ridge diagnostics")
    return _freeze(result), {
        "augmented_numerical_rank": int(rank),
        "smallest_equilibrated_singular_value": float(singular[-1]),
        "column_scale_min": float(scales.min()), "column_scale_max": float(scales.max()),
        "ridge": lam, "objective": value,
        "stationarity_residual_fro": stationarity,
        "historical_weight_recovery_claimed": False,
    }


def perturbation_bound(summary, field, *, ridge, drift_spectral_bound,
                       evidence_scope, prior=None):
    """Bound optimum displacement for H_true=H_summary+E, ||E||2<=epsilon.

    Epsilon must cover the whole represented panel. Outputs are float64
    diagnostics, not outward-rounded enclosures or unknown-population bounds.
    """
    r, rhs, _, residual = _validate(summary)
    lam = _positive(ridge, "ridge")
    if isinstance(drift_spectral_bound, (bool, np.bool_)):
        raise ValueError("invalid drift bound")
    try:
        eps = float(drift_spectral_bound)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("invalid drift bound") from exc
    if not math.isfinite(eps) or eps < 0:
        raise ValueError("drift bound must be finite and nonnegative")
    if not isinstance(evidence_scope, str) or not evidence_scope:
        raise ValueError("the drift bound requires an explicit evidence scope")
    shape = (rhs.shape[1], r.shape[1])
    w = _centered(field, shape, "field")
    before = np.zeros(shape) if prior is None else _centered(prior, shape, "prior")
    fit = r @ w.T-rhs
    full_residual = math.sqrt(math.fsum((residual, _norm2(fit))))
    gradient = (r.T @ fit).T + lam * (w-before)
    zeta = float(np.linalg.norm(gradient))
    h_norm = float(np.linalg.norm(r, ord=2))
    w_norm = float(np.linalg.norm(w))
    g = zeta + eps*full_residual + (h_norm*eps+eps*eps)*w_norm
    distance = g/lam
    gap = (g*distance)/2.0
    values = (full_residual, zeta, h_norm, w_norm, g, distance, gap)
    if not all(math.isfinite(x) for x in values):
        raise ValueError("nonfinite perturbation bound")
    return {
        "ridge": lam, "drift_spectral_bound": eps,
        "drift_evidence_scope": evidence_scope,
        "full_residual_fro_including_orthogonal_part": full_residual,
        "summary_stationarity_residual_fro": zeta,
        "design_spectral_norm": h_norm, "field_fro_norm": w_norm,
        "true_stationarity_upper_bound": g,
        "solution_error_upper_bound": distance,
        "objective_gap_upper_bound": gap,
        "population_or_unseen_task_claimed": False,
        "interval_rounding_enclosure_claimed": False,
    }
