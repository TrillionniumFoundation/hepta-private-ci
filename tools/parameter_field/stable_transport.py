"""Regularized readout repair with an explicit metric and update norm budget.

The thin SVD uses no normal-equation factorization or spectral truncation.
Reported residuals are float64 diagnostics, not interval bounds.
"""

from dataclasses import dataclass
import math
import numpy as np


class StoredBudgetError(ValueError):
    """The represented output exceeds the declared update budget tolerance."""


class IllConditionedReadoutError(ValueError):
    """An undamped inverse is not resolved at the declared numerical rank scale."""


@dataclass(frozen=True)
class StableReadout:
    field: np.ndarray
    diagnostics: dict


def _matrix(value, name):
    a = np.asarray(value)
    if (a.ndim != 2 or min(a.shape) < 1 or np.iscomplexobj(a)
            or not np.issubdtype(a.dtype, np.number)):
        raise ValueError(name + " must be a nonempty real numeric matrix")
    a = np.asarray(a, dtype=np.float64)
    if not np.isfinite(a).all():
        raise ValueError(name + " must be finite")
    return a


def _scalar(value, name):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be a nonnegative real scalar")
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError(name + " must be a nonnegative real scalar") from error
    if not math.isfinite(result) or result < 0:
        raise ValueError(name + " must be finite and nonnegative")
    return result


def _center(a):
    return a - a.mean(axis=1, keepdims=True)


def _norm(a):
    scale = float(np.max(np.abs(a)))
    return 0.0 if scale == 0 else scale * float(np.sqrt(np.sum((a / scale) ** 2)))


def _path(singular, projected, damping):
    gain = np.zeros_like(singular)
    positive = singular > 0
    if damping == 0:
        gain[positive] = 1.0 / singular[positive]
    else:
        denominator = np.hypot(singular, math.sqrt(damping))
        gain = (singular / denominator) / denominator
    coordinates = gain[:, None] * projected
    if not np.isfinite(coordinates).all():
        raise FloatingPointError("unrepresentable singular-space solution")
    return coordinates, gain


def _solve_path(singular, projected, ridge, radius, undamped_cutoff):
    if radius == 0:
        return np.zeros_like(projected), np.zeros_like(singular), None, 0, None
    unresolved = ridge == 0 and np.any((singular > 0) & (singular <= undamped_cutoff))
    if unresolved and radius is None:
        raise IllConditionedReadoutError("undamped inverse is unresolved; supply positive ridge or a radius")
    unconstrained_norm = None
    if not unresolved:
        try:
            unconstrained, gain = _path(singular, projected, ridge)
            unconstrained_norm = _norm(unconstrained)
            if not math.isfinite(unconstrained_norm):
                raise FloatingPointError("unrepresentable unconstrained norm")
        except FloatingPointError:
            if radius is None or ridge > 0:
                raise
    if unconstrained_norm is not None and (radius is None or unconstrained_norm <= radius):
        return unconstrained, gain, 0.0, 0, unconstrained_norm
    gradient_norm = _norm(singular[:, None] * projected)
    upper = max(float(np.nextafter(ridge, np.inf)), gradient_norm / radius)
    if not math.isfinite(upper) or upper <= ridge:
        raise ValueError("trust-region multiplier exceeds the float64 profile")
    coordinates, gain = _path(singular, projected, upper)
    for _ in range(16):
        if _norm(coordinates) <= radius:
            break
        upper *= 2.0
        if not math.isfinite(upper):
            raise ValueError("cannot bracket a finite trust-region multiplier")
        coordinates, gain = _path(singular, projected, upper)
    else:
        raise ValueError("cannot establish a feasible multiplier bracket")
    lower = ridge
    iterations = 0
    for iterations in range(1, 161):
        midpoint = lower + (upper - lower) / 2.0
        if midpoint == lower or midpoint == upper:
            break
        trial, trial_gain = _path(singular, projected, midpoint)
        if _norm(trial) > radius:
            lower = midpoint
        else:
            upper, coordinates, gain = midpoint, trial, trial_gain
    return coordinates, gain, upper - ridge, iterations, unconstrained_norm


def solve_stable_readout(hidden, target_logits, prior, *, ridge=0.0, radius=None,
                         row_weights=None, feature_metric=None,
                         storage_dtype="float64", budget_atol=1e-10, budget_rtol=1e-10):
    """Fit centered target logits while bounding the readout change.

    With D=(W-prior).T, C the outcome-centering projection and M the positive
    feature metric, minimize sum_i q_i ||(H D-R)_i C||^2/2 + ridge*tr(D.T M D)/2
    subject to sqrt(tr(D.T M D)) <= radius when a radius is supplied.
    R=target_logits-H prior.T. Default q_i=1/n; explicit weights are NOT
    renormalized. A missing metric is the identity. No singular directions are
    discarded for positive damping. An unresolved undamped inverse is refused
    without a radius or uses the positive-damping budget path with a radius.
    Computed exact zero directions receive no update. Zero radius is separate.

    The stored field is replayed in float64, including after float32 storage.
    An exceeded stored budget raises instead of silently scaling the solution.
    KKT and dual residuals are numerical diagnostics, not rigorous intervals.
    """
    h, target, base = (_matrix(hidden, "hidden"), _matrix(target_logits, "target_logits"),
                       _matrix(prior, "prior"))
    n, d = h.shape
    if target.shape[0] != n or target.shape[1] < 2 or base.shape != (target.shape[1], d):
        raise ValueError("hidden, target and prior dimensions disagree")
    ridge = _scalar(ridge, "ridge")
    radius = None if radius is None else _scalar(radius, "radius")
    budget_atol, budget_rtol = _scalar(budget_atol, "budget_atol"), _scalar(budget_rtol, "budget_rtol")
    if storage_dtype not in ("float32", "float64"):
        raise ValueError("storage_dtype must be float32 or float64")
    if row_weights is None:
        weights = np.full(n, 1.0 / n)
    else:
        raw = np.asarray(row_weights)
        if (raw.shape != (n,) or np.iscomplexobj(raw)
                or not np.issubdtype(raw.dtype, np.number)):
            raise ValueError("row_weights must be a real numeric vector")
        weights = raw.astype(np.float64)
        if not np.isfinite(weights).all() or np.any(weights < 0) or not np.any(weights > 0):
            raise ValueError("row_weights must be finite, nonnegative and nonzero")
    factor, symmetry_error = None, 0.0
    if feature_metric is not None:
        metric = _matrix(feature_metric, "feature_metric")
        if metric.shape != (d, d) or not np.allclose(metric, metric.T, atol=1e-14, rtol=1e-12):
            raise ValueError("feature_metric must be symmetric with the feature dimensions")
        symmetry_error = _norm(metric - metric.T)
        metric = metric / 2.0 + metric.T / 2.0
        try:
            factor = np.linalg.cholesky(metric)
        except np.linalg.LinAlgError as error:
            raise ValueError("feature_metric must be positive definite") from error
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            residual_target = _center(target - h @ base.T)
            roots = np.sqrt(weights)[:, None]
            a = roots * (h if factor is None else np.linalg.solve(factor, h.T).T)
            y = roots * residual_target
            u, singular, vh = np.linalg.svd(a, full_matrices=False)
            projected = u.T @ y
            undamped_cutoff = float(singular[0] * max(a.shape) * np.finfo(np.float64).eps)
            coordinates, gain, multiplier, iterations, unconstrained_norm = _solve_path(
                singular, projected, ridge, radius, undamped_cutoff)
            z = vh.T @ coordinates
            delta = z if factor is None else np.linalg.solve(factor.T, z)
            candidate = base.copy() if radius == 0 else base + delta.T
            stored = candidate.astype(storage_dtype)
            actual_delta = stored.astype(np.float64).T - base.T
            actual_z = actual_delta if factor is None else factor.T @ actual_delta
            actual_norm = _norm(actual_z)
            if radius == 0 and not np.array_equal(stored.astype(np.float64), base):
                raise StoredBudgetError("zero radius cannot store the prior exactly in this dtype")
            budget_limit = None if radius is None else radius + budget_atol + budget_rtol * radius
            if radius is not None and actual_norm > budget_limit:
                raise StoredBudgetError("stored readout exceeds the update budget tolerance")
            residual = _center(a @ actual_z - y)
            loss = 0.5 * _norm(residual) ** 2
            objective = loss + 0.5 * ridge * actual_norm ** 2
            before = 0.5 * _norm(y) ** 2
            damping = None if multiplier is None else ridge + multiplier
            stationarity = (None if damping is None else
                            _norm(a.T @ residual + damping * actual_z))
            complementarity = (None if multiplier is None or radius is None else
                               0.5 * multiplier * abs(actual_norm ** 2 - radius ** 2))
            dual = None
            if multiplier is not None:
                dual = before - 0.5 * float(np.sum((singular * gain)[:, None] * projected ** 2))
                if radius is not None:
                    dual -= 0.5 * multiplier * radius ** 2
            replay_error = _center(h @ stored.astype(np.float64).T - target)
            numerical_rank = int(np.count_nonzero(
                singular > singular[0] * max(a.shape) * np.finfo(np.float64).eps))
            diagnostics = {
                "observations": n, "features": d, "outcomes": target.shape[1],
                "row_weight_sum": float(weights.sum()), "default_weights_are_mean": row_weights is None,
                "ridge": ridge, "radius": radius, "trust_multiplier": multiplier,
                "effective_damping": damping, "multiplier_iterations": iterations,
                "zero_radius_degenerate": radius == 0,
                "unconstrained_metric_update_norm": unconstrained_norm,
                "stored_metric_update_norm": actual_norm,
                "stored_frobenius_update_norm": _norm(actual_delta),
                "stored_common_logit_update_norm": _norm(actual_delta.mean(axis=1, keepdims=True)),
                "stored_budget_limit": budget_limit,
                "metric_supplied": feature_metric is not None,
                "metric_symmetry_adjustment_frobenius": symmetry_error / 2.0,
                "numerical_rank_for_diagnostics": numerical_rank,
                "undamped_numerical_rank_threshold": undamped_cutoff,
                "unresolved_undamped_inverse_skipped": bool(ridge == 0 and np.any(
                    (singular > 0) & (singular <= undamped_cutoff))),
                "singular_directions_discarded": 0,
                "largest_singular_value": float(singular[0]),
                "smallest_positive_singular_value": (float(singular[singular > 0][-1])
                                                      if np.any(singular > 0) else None),
                "weighted_target_to_metric_update_gain": float(gain.max()),
                "prior_weighted_half_squared_error": before,
                "stored_weighted_half_squared_error": loss,
                "stored_regularized_objective": objective,
                "stored_objective_decrease": before - objective,
                "stored_centered_logit_max_error": float(np.abs(replay_error).max()),
                "stored_kkt_stationarity_norm": stationarity,
                "stored_complementarity_abs": complementarity,
                "dual_objective_float64": dual,
                "primal_minus_dual_float64": None if dual is None else objective - dual,
                "storage_dtype": storage_dtype, "replay_compute_dtype": "float64",
                "native_storage_dtype_replay": storage_dtype == "float64",
                "population_quality_evaluated": False, "interval_rounding_verified": False,
                "coordinate_scope": "the supplied features and feature metric",
            }
    except (FloatingPointError, OverflowError, np.linalg.LinAlgError) as error:
        raise ValueError("numerical scale exceeds the stable readout float64 profile") from error
    if not np.isfinite(stored).all() or any(isinstance(v, float) and not math.isfinite(v)
                                          for v in diagnostics.values()):
        raise ValueError("nonfinite stored field or diagnostics")
    stored.flags.writeable = False
    return StableReadout(stored, diagnostics)


def stable_transport_readout(anchor_before, anchor_after, base_field, *,
                             proposed_field=None, ridge=0.0, radius=None,
                             row_weights=None, feature_metric=None,
                             storage_dtype="float64", budget_atol=1e-10, budget_rtol=1e-10):
    """Repair paired observations after an untied readout's backbone changed.

    Rows must identify the same inputs; the new backbone must stay frozen.
    A width change requires an explicit prior in the new coordinates.
    """
    h0 = _matrix(anchor_before, "anchor_before")
    h1 = _matrix(anchor_after, "anchor_after")
    w0 = _matrix(base_field, "base_field")
    if h0.shape[0] != h1.shape[0] or h0.shape[1] != w0.shape[1]:
        raise ValueError("paired anchor rows or original field dimensions disagree")
    if proposed_field is None:
        if h0.shape[1] != h1.shape[1]:
            raise ValueError("changed feature width requires a new-coordinate prior")
        prior = w0
    else:
        prior = _matrix(proposed_field, "proposed_field")
    try:
        with np.errstate(over="raise", invalid="raise", under="ignore"):
            target = h0 @ w0.T
    except FloatingPointError as error:
        raise ValueError("old anchor logits exceed the float64 profile") from error
    solved = solve_stable_readout(
        h1, target, prior, ridge=ridge, radius=radius, row_weights=row_weights,
        feature_metric=feature_metric, storage_dtype=storage_dtype,
        budget_atol=budget_atol, budget_rtol=budget_rtol)
    diagnostics = dict(solved.diagnostics)
    diagnostics.update({"old_width": h0.shape[1], "new_width": h1.shape[1],
                        "paired_anchor_rows": len(h0),
                        "backbone_must_remain_fixed": True,
                        "protection_scope": "weighted supplied paired observations"})
    return StableReadout(solved.field, diagnostics)
