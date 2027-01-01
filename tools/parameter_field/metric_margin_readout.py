"""Single-query metric projection for an algebraic parent-model teacher.

Only Summary.r defines A = R.T R + ridge I. The existing rhs and orthogonal
residual are validated for ABI compatibility, but are not this objective.
No formed Gram or explicit inverse is used in the default solver.
"""
import math
import time
import numpy as np

from .mergeable_readout import _validate, leaf
from .margin_readout import (
    _freeze, _margin, _norm, _positive, _real, field_identity,
    project_target_margin,
)


def feature_only_summary(hidden, row_ids, coordinate_id):
    """Existing Summary ABI with two zero dummy RHS columns, not q targets.

    Existing merge() can combine disjoint objects produced by this function.
    A wire codec that elides the dummy zeros is not implemented here.
    """
    h = _real(hidden, 2, "hidden")
    return leaf(h, np.zeros((h.shape[0], 2)), row_ids, coordinate_id)


def _triangular_solve(upper, rhs, *, transpose=False):
    """Finite forward/back substitution for one RHS; O(d^2) reference."""
    n = upper.shape[0]
    out = np.zeros(n)
    indices = range(n) if transpose else range(n-1, -1, -1)
    for i in indices:
        if transpose:
            coefficients, previous = upper[:i, i], out[:i]
        else:
            coefficients, previous = upper[i, i+1:], out[i+1:]
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            products = coefficients*previous
        if (not np.isfinite(products).all()
                or np.any((coefficients != 0.) & (previous != 0.) & (products == 0.))):
            raise ValueError("triangular dot product loses representable components")
        partial = np.dot(coefficients, previous)
        diagonal = float(upper[i, i])
        if diagonal == 0. or not math.isfinite(diagonal):
            raise ValueError("triangular factor is numerically singular")
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            numerator = rhs[i]-partial
            value = numerator/diagonal
        if not math.isfinite(float(value)):
            raise ValueError("triangular solve is not representable")
        if numerator != 0. and value == 0.:
            raise ValueError("triangular solve component underflows")
        out[i] = value
    return out


def _joint_divide(values, denominator_a, denominator_b, name):
    """Componentwise a/(b*c), with no intermediate a/b or b*c.

    Known nonzero components that cannot survive this F64 representation are
    rejected. This is a conservative numerical domain, not infeasibility.
    """
    values = np.asarray(values, dtype=np.float64)
    a = np.asarray(denominator_a, dtype=np.float64)
    b = np.asarray(denominator_b, dtype=np.float64)
    if (not np.isfinite(a).all() or not np.isfinite(b).all()
            or np.any(a <= 0.) or np.any(b <= 0.)):
        raise ValueError(name + " has invalid scale")
    mv, ev = np.frexp(values)
    ma, ea = np.frexp(a)
    mb, eb = np.frexp(b)
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        result = np.ldexp(mv/(ma*mb), ev.astype(np.int64)-ea-eb)
    if not np.isfinite(result).all():
        raise ValueError(name + " is not representable")
    if np.any((values != 0.) & (result == 0.)):
        raise ValueError(name + " component underflows")
    return result


def _scaled_ratio(values, numerator, denominator_a, denominator_b):
    """values*numerator/(denominator_a*denominator_b), without that product."""
    mn, en = math.frexp(numerator)
    ma, ea = math.frexp(denominator_a)
    mb, eb = math.frexp(denominator_b)
    mantissa, exponent = np.frexp(values)
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        result = np.ldexp(mantissa*(mn/(ma*mb)),
                          exponent.astype(np.int64)+en-ea-eb)
    if not np.isfinite(result).all():
        raise ValueError("balanced factor is not representable")
    if np.any((values != 0.) & (result == 0.)):
        raise ValueError("balanced factor underflows")
    return result


def _energy(norm):
    value = (0.5*norm)*norm
    if not math.isfinite(value):
        raise ValueError("metric energy is not representable")
    return value


def minimum_metric_margin_patch(summary, source_coordinate_id, field, hidden,
                                target, margin, ridge, *,
                                max_update_norm=None, max_metric_energy=None):
    """Return rank-one factors and full F64 materialization diagnostics.

    Objective: ||R Delta_W.T||_F^2/2 + ridge*||Delta_W||_F^2/2.
    Teacher is algebraic H_ret @ W0.T for this same parent and feature basis.
    This is soft retention, not exact protection or a natural-quality claim.
    """
    started = time.perf_counter()
    r, ignored_rhs, ids, ignored_residual = _validate(summary)
    if (not isinstance(source_coordinate_id, str) or not source_coordinate_id
            or source_coordinate_id != summary.coordinate_id):
        raise ValueError("source coordinate identity mismatch")
    w = _real(field, 2, "field")
    h = _real(hidden, 1, "hidden")
    width = r.shape[1]
    if w.shape[0] < 2 or w.shape[1] != width or h.shape != (width,):
        raise ValueError("field, summary, and hidden dimensions disagree")
    ridge = _positive(ridge, "ridge")
    norm_budget = None if max_update_norm is None else _positive(max_update_norm, "update budget")
    energy_budget = None if max_metric_energy is None else _positive(max_metric_energy, "metric energy budget")
    validated = time.perf_counter()
    with np.errstate(over="ignore", invalid="ignore"):
        scores = w @ h
    delta, projection = project_target_margin(scores, target, margin)
    projected = time.perf_counter()
    qr_seconds = query_seconds = 0.
    factor_shape = [r.shape[0]+width, width]
    diagnostics = {"equilibrated_rank": None, "factorization_skipped_noop": not bool(np.any(delta))}
    if not np.any(delta):
        left, right = np.zeros(w.shape[0]), np.zeros(width)
        predicted_metric_norm = 0.
    else:
        h_norm = _norm(h)
        if h_norm == 0.:
            raise ValueError("zero hidden vector cannot realize the requested margin")
        factor_start = time.perf_counter()
        augmented = np.vstack((r, math.sqrt(ridge)*np.eye(width)))
        scales = np.array([_norm(augmented[:, j]) for j in range(width)])
        if np.any(scales <= 0.) or not np.isfinite(scales).all():
            raise ValueError("invalid augmented column scales")
        equilibrated = _joint_divide(augmented, 1., scales,
                                     "augmented equilibration")
        if not np.isfinite(equilibrated).all():
            raise ValueError("equilibrated factor input is not finite")
        upper = np.linalg.qr(equilibrated, mode="r")
        if not np.isfinite(upper).all():
            raise ValueError("QR factor is not finite")
        singular = np.linalg.svd(upper, compute_uv=False)
        if not np.isfinite(singular).all():
            raise ValueError("factor singular spectrum is not finite")
        tolerance = max(augmented.shape)*np.finfo(float).eps*float(singular[0])
        rank = int(np.count_nonzero(singular > tolerance))
        if rank != width:
            raise ValueError("metric system loses numerical rank after equilibration")
        factor_end = time.perf_counter()
        rhs = _joint_divide(h, h_norm, scales, "scaled query")
        if not np.isfinite(rhs).all():
            raise ValueError("scaled query is not representable")
        z = _triangular_solve(upper, rhs, transpose=True)
        z_norm = _norm(z)
        if z_norm == 0.:
            raise ValueError("whitened query is numerically unresolved")
        unit_z = _joint_divide(z, z_norm, 1., "whitened query normalization")
        transformed = _triangular_solve(upper, unit_z)
        direction = _joint_divide(transformed, scales, 1., "metric direction")
        if not np.isfinite(direction).all():
            raise ValueError("metric direction is not representable")
        direction_norm = _norm(direction)
        if direction_norm == 0.:
            raise ValueError("metric direction underflows")
        right = _joint_divide(direction, direction_norm, 1.,
                              "metric direction normalization")
        left = _scaled_ratio(delta, direction_norm, h_norm, z_norm)
        predicted_metric_norm = float(_scaled_ratio(
            np.array([_norm(delta)]), 1., h_norm, z_norm)[0])
        diagnostics = {
            "equilibrated_rank": rank, "factorization_skipped_noop": False,
            "rank_tolerance": tolerance,
            "largest_equilibrated_singular_value": float(singular[0]),
            "smallest_equilibrated_singular_value": float(singular[-1]),
            "column_scale_min": float(scales.min()), "column_scale_max": float(scales.max()),
            "hidden_norm": h_norm, "normalized_query_whitened_norm": z_norm,
            "gamma_log2": 2*(math.log2(h_norm)+math.log2(z_norm)),
            "first_triangular_residual_norm": _norm(upper.T@z-rhs),
            "second_triangular_residual_norm": _norm(upper@transformed-unit_z),
        }
        qr_seconds = factor_end-factor_start
        query_seconds = time.perf_counter()-factor_end
    checked_start = time.perf_counter()
    requested_fro = _norm(left)*_norm(right)
    factor_retention = _norm(left)*_norm(r@right)
    factor_metric_norm = math.hypot(factor_retention, math.sqrt(ridge)*requested_fro)
    if not math.isfinite(factor_metric_norm):
        raise ValueError("factor metric norm is not representable")
    metric_identity_error = abs(factor_metric_norm-predicted_metric_norm)
    if metric_identity_error > 1e-8*max(factor_metric_norm, predicted_metric_norm, np.finfo(float).tiny):
        raise ValueError("metric energy identity is numerically unresolved")
    with np.errstate(over="ignore", invalid="ignore"):
        factored_change = left*float(np.dot(right, h))
    if not np.isfinite(factored_change).all():
        raise ValueError("factored score change is not finite")
    score_change_error = _norm(factored_change-delta)
    if score_change_error > 1e-8*max(_norm(delta), np.finfo(float).tiny):
        raise ValueError("query normalization is numerically unresolved")
    with np.errstate(over="ignore", invalid="ignore"):
        requested_delta = left[:, None]*right[None, :]
    if np.any((left[:, None] != 0.) & (right[None, :] != 0.) & (requested_delta == 0.)):
        raise ValueError("patch product component underflows")
    with np.errstate(over="ignore", invalid="ignore"):
        candidate = w+requested_delta
        actual_delta = candidate-w
        actual_scores = candidate@h
        retained_change = r@actual_delta.T
    if not all(np.isfinite(a).all() for a in (candidate, actual_delta, actual_scores, retained_change)):
        raise ValueError("materialized candidate or diagnostics are not finite")
    actual_margin = _margin(actual_scores, int(target), float(margin))
    actual_fro = _norm(actual_delta)
    retention_norm = _norm(retained_change)
    metric_norm = math.hypot(retention_norm, math.sqrt(ridge)*actual_fro)
    if abs(metric_norm-predicted_metric_norm) > 1e-8*max(
            metric_norm, predicted_metric_norm, np.finfo(float).tiny):
        raise ValueError("materialized metric optimality is numerically unresolved")
    requested_energy = _energy(factor_metric_norm)
    actual_energy = _energy(metric_norm)
    if norm_budget is not None and max(requested_fro, actual_fro) > norm_budget:
        raise ValueError("edit exceeds the supplied update budget")
    if energy_budget is not None and max(requested_energy, actual_energy) > energy_budget:
        raise ValueError("edit exceeds the supplied metric energy budget")
    checked_end = time.perf_counter()
    base_identity = field_identity(w)
    finished = time.perf_counter()
    info = {
        **projection, **diagnostics,
        "source_coordinate_id": source_coordinate_id,
        "base_field_sha256": base_identity,
        "field_shape": list(w.shape), "ridge": ridge,
        "target_semantics": "same_parent_algebraic_teacher_on_same_fixed_features",
        "summary_rhs_used": False, "summary_orthogonal_residual_used": False,
        "ignored_rhs_columns": int(ignored_rhs.shape[1]),
        "ignored_orthogonal_residual_squared": ignored_residual,
        "feature_parent_consistency_is_caller_obligation": True,
        "actual_f32_teacher_rounding_in_objective": False,
        "retention_is_soft": True,
        "requested_update_frobenius_norm": requested_fro,
        "materialized_update_frobenius_norm": actual_fro,
        "update_frobenius_norm": actual_fro,
        "factor_retention_drift_norm": factor_retention,
        "materialized_summary_retention_drift_norm": retention_norm,
        "predicted_metric_norm": predicted_metric_norm,
        "factor_metric_norm": factor_metric_norm,
        "materialized_metric_norm": metric_norm,
        "requested_metric_energy": requested_energy,
        "materialized_metric_energy": actual_energy,
        "metric_energy_underflowed": bool(metric_norm > 0. and actual_energy == 0.),
        "metric_norm_identity_error": metric_identity_error,
        "factored_score_change_residual_norm": score_change_error,
        "materialized_f64_margin": actual_margin,
        "materialized_f64_margin_violation": max(0., float(margin)-actual_margin),
        "original_row_count": len(ids), "factor_shape": factor_shape,
        "feature_metric_r_numeric_bytes": r.nbytes,
        "validated_summary_numeric_bytes": r.nbytes+ignored_rhs.nbytes+8,
        "factor_numeric_bytes": left.nbytes+right.nbytes,
        "dense_update_numeric_bytes": candidate.nbytes,
        "explicit_buffer_bytes": {
            "augmented_if_edit": factor_shape[0]*width*8 if np.any(delta) else 0,
            "equilibrated_if_edit": factor_shape[0]*width*8 if np.any(delta) else 0,
            "upper_if_edit": width*width*8 if np.any(delta) else 0,
            "requested_delta": requested_delta.nbytes,
            "candidate": candidate.nbytes, "actual_delta": actual_delta.nbytes,
            "retained_change": retained_change.nbytes,
        },
        "peak_memory_measured": False,
        "buffer_count_excludes_lapack_workspace_and_temporaries": True,
        "dense_materialization_included": True,
        "source_feature_extraction_included": False,
        "network_cost_included": False,
        "solver": "column-equilibrated augmented QR, rank SVD, triangular substitution",
        "formed_gram_or_explicit_inverse": False,
        "timings_seconds": {
            "validation": validated-started,
            "score_projection": projected-validated,
            "augmented_qr_and_rank": qr_seconds,
            "query_solve": query_seconds,
            "materialization_and_checks": checked_end-checked_start,
            "field_identity": finished-checked_end,
            "total": finished-started,
        },
        "float64_diagnostics_only": True,
        "known_component_underflow_policy": "reject at scaling, solve, and patch product",
        "natural_quality_claimed": False,
        "full_model_weight_recovery_claimed": False,
    }
    return _freeze(left), _freeze(right), info
