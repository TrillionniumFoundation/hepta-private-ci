"""Protected interpolation of selected multi-query logit displacements.

This is a finite fixed-feature construction. It minimizes the Frobenius
change for the selected score displacements, not over all margin-feasible
displacements. Full row rank outside the protected span is required.
"""
import math
import time
import numpy as np
from .margin_readout import (
    _freeze, _margin, _norm, _positive, _real, field_identity,
    project_target_margin,
)
from .mergeable_readout import _ids


def completion_margin_patch(field, hidden, targets, margin, *,
                            query_ids, coordinate_id, protected_basis=None,
                            max_update_norm=None, max_protected_drift=None):
    """Return q-by-r and d-by-r factors, and F64 materialization diagnostics."""
    started = time.perf_counter()
    w = _real(field, 2, "field")
    h = _real(hidden, 2, "query hidden")
    if (w.shape[0] < 2 or w.shape[1] < 1 or h.shape[0] < 1
            or h.shape[1] != w.shape[1]):
        raise ValueError("field and query dimensions disagree")
    n, d = h.shape
    ids = _ids(query_ids)
    if len(ids) != n:
        raise ValueError("query identity count disagrees")
    if not isinstance(coordinate_id, str) or not coordinate_id:
        raise ValueError("missing coordinate identity")
    labels = tuple(targets)
    if len(labels) != n:
        raise ValueError("target count disagrees")
    margin = _positive(margin, "margin")
    budget = None if max_update_norm is None else _positive(max_update_norm, "update budget")
    drift_budget = None
    if max_protected_drift is not None:
        if isinstance(max_protected_drift, (bool, np.bool_)):
            raise ValueError("invalid protected drift budget")
        drift_budget = float(max_protected_drift)
        if not math.isfinite(drift_budget) or drift_budget < 0:
            raise ValueError("invalid protected drift budget")
    q = np.empty((d, 0)) if protected_basis is None else _real(protected_basis, 2, "protected basis")
    if q.shape[0] != d or q.shape[1] > d:
        raise ValueError("protected basis dimensions disagree")
    ortho = _norm(q.T@q-np.eye(q.shape[1]))
    if ortho > 1e-10:
        raise ValueError("protected basis must be orthonormal")
    with np.errstate(over="ignore", invalid="ignore"):
        old_scores = h@w.T
    displacements, projections = [], []
    for row, label in zip(old_scores, labels):
        delta, record = project_target_margin(row, label, margin)
        displacements.append(delta)
        projections.append(record)
    target_change = np.stack(displacements)
    if not np.any(target_change):
        left, right = np.zeros((w.shape[0], 0)), np.zeros((d, 0))
        singular = np.empty(0)
        tolerance = 0.
        resolution_floor = 0.
        rank = 0
    else:
        if q.shape[1] == d:
            raise ValueError("full protection has no editable feature direction")
        if q.shape[1]:
            full, _ = np.linalg.qr(q, mode="complete")
            complement = full[:, q.shape[1]:]
        else:
            complement = np.eye(d)
        with np.errstate(over="ignore", invalid="ignore"):
            reduced = h@complement
        if not np.isfinite(reduced).all():
            raise ValueError("reduced features are not representable")
        u, singular, vt = np.linalg.svd(reduced, full_matrices=False)
        if not all(np.isfinite(x).all() for x in (u, singular, vt)):
            raise ValueError("SVD is not finite")
        resolution_floor = 1e-12*max(_norm(h), np.finfo(float).tiny)
        tolerance = max(max(reduced.shape)*np.finfo(float).eps*float(singular[0]),
                        resolution_floor)
        rank = int(np.count_nonzero(singular > tolerance))
        if rank != n:
            raise ValueError("selected-displacement interpolation needs resolved full row rank")
        with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
            coefficients = target_change.T@u
            left = coefficients/singular
            right = complement@vt.T
        if not np.isfinite(left).all() or not np.isfinite(right).all():
            raise ValueError("interpolation factors are not representable")
        if np.any((coefficients != 0.) & (left == 0.)):
            raise ValueError("interpolation coefficient underflows")
        if _norm(right.T@right-np.eye(rank)) > 1e-9:
            raise ValueError("right factor orthogonality is unresolved")
    with np.errstate(over="ignore", invalid="ignore"):
        requested = left@right.T
        candidate = w+requested
        actual_change = candidate-w
        scores = h@candidate.T
        requested_scores = h@requested.T
        protected_change = actual_change@q
        requested_protected_change = requested@q
    if not all(np.isfinite(x).all() for x in (
            requested, candidate, actual_change, scores, requested_scores, protected_change, requested_protected_change)):
        raise ValueError("materialized candidate or checks are not finite")
    interpolation_error = _norm(requested_scores-target_change)
    if interpolation_error > 1e-8*max(_norm(target_change), np.finfo(float).tiny):
        raise ValueError("selected score interpolation is numerically unresolved")
    margins = [_margin(scores[i], int(labels[i]), margin) for i in range(n)]
    requested_norm, actual_norm = _norm(requested), _norm(actual_change)
    drift = _norm(protected_change)
    requested_drift = _norm(requested_protected_change)
    protection_tolerance = 1e-8*max(_norm(target_change), np.finfo(float).tiny)
    if max(drift, requested_drift) > protection_tolerance:
        raise ValueError("original-space protection is numerically unresolved")
    if budget is not None and max(requested_norm, actual_norm) > budget:
        raise ValueError("edit exceeds the requested or materialized update budget")
    if drift_budget is not None and drift > drift_budget:
        raise ValueError("materialized edit exceeds protected drift budget")
    return _freeze(left), _freeze(right), {
        "base_field_sha256": field_identity(w), "field_shape": list(w.shape),
        "coordinate_id": coordinate_id, "query_ids": list(ids),
        "target_indices": [int(x) for x in labels], "requested_margin": margin,
        "query_count": n, "rank": rank, "full_row_rank_required_when_editing": True,
        "singular_values": singular.tolist(), "rank_tolerance": tolerance,
        "original_feature_projection_resolution_floor": resolution_floor,
        "protected_basis_columns": q.shape[1],
        "protected_basis_orthogonality_residual": ortho,
        "selected_score_change_norm": _norm(target_change),
        "selected_score_interpolation_error": interpolation_error,
        "requested_update_frobenius_norm": requested_norm,
        "materialized_update_frobenius_norm": actual_norm,
        "materialized_protected_change_norm": drift,
        "requested_protected_change_norm": requested_drift,
        "protection_numerical_tolerance": protection_tolerance,
        "materialized_margins": margins,
        "minimum_scope": "chosen_logit_displacements_with_exact_protected_span_in_real_arithmetic",
        "global_margin_minimum_claimed": False,
        "target_prefix_features_required_for_completion": True,
        "untied_unchanged_backbone_is_caller_obligation": True,
        "fresh_complete_generation_still_required": True,
        "factor_numeric_bytes": left.nbytes+right.nbytes,
        "dense_materialization_included": True,
        "feature_network_and_consumer_cost_included": False,
        "wall_seconds": time.perf_counter()-started,
        "float64_diagnostics_only": True,
        "score_projections": projections,
    }


def apply_completion_patch(field, left, right, *, expected_field_sha256):
    w = _real(field, 2, "field")
    a, b = _real(left, 2, "left"), _real(right, 2, "right")
    if a.shape[0] != w.shape[0] or b.shape[0] != w.shape[1] or a.shape[1] != b.shape[1]:
        raise ValueError("patch dimensions disagree")
    if field_identity(w) != expected_field_sha256:
        raise ValueError("patch base field identity mismatch")
    with np.errstate(over="ignore", invalid="ignore"):
        candidate = w+a@b.T
    if not np.isfinite(candidate).all():
        raise ValueError("materialized candidate is not finite")
    return _freeze(candidate)
