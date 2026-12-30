"""Metric-bounded repair of one scorer shared across candidate groups."""

from dataclasses import dataclass
import math
import numpy as np

from .stable_transport import StoredBudgetError, _matrix, _norm, _scalar, solve_stable_readout


@dataclass(frozen=True)
class SharedScorer:
    weight: np.ndarray
    diagnostics: dict


def solve_shared_scorer(grouped_hidden, target_logits, prior, *, ridge=0.0,
                        radius=None, group_weights=None, feature_metric=None,
                        storage_dtype="float64", budget_atol=1e-10, budget_rtol=1e-10):
    """Fit group-centered logits with one physical scorer row.

    Hidden is (groups, candidates, features), target (groups, candidates), prior
    (features,). Candidate mass is uniform within each group. Group weights
    default to 1/groups; supplied weights keep their mass. The loss is half the
    weighted mean squared centered error plus ridge/2 times metric update norm
    squared. A shared bias stays outside the solve. Two virtual opposite rows
    reduce to stable readout repair; the physical model still has one row.
    """
    raw = np.asarray(grouped_hidden)
    if raw.ndim != 3 or raw.shape[0] < 1 or raw.shape[1] < 2 or raw.shape[2] < 1:
        raise ValueError("hidden must have shape (groups, candidates>=2, features)")
    groups, candidates, features = raw.shape
    h = _matrix(raw.reshape(-1, features), "grouped_hidden").reshape(raw.shape)
    target = _matrix(target_logits, "target_logits")
    p = np.asarray(prior)
    if p.ndim != 1 or p.shape != (features,) or target.shape != (groups, candidates):
        raise ValueError("shared scorer dimensions disagree")
    p = _matrix(p[None, :], "prior")[0]
    ridge = _scalar(ridge, "ridge")
    radius = None if radius is None else _scalar(radius, "radius")
    atol, rtol = _scalar(budget_atol, "budget_atol"), _scalar(budget_rtol, "budget_rtol")
    if group_weights is None:
        mass = np.full(groups, 1.0 / groups)
    else:
        a = np.asarray(group_weights)
        if a.shape != (groups,):
            raise ValueError("group_weights must have one entry per group")
        mass = _matrix(a[None, :], "group_weights")[0]
        if np.any(mass < 0) or not np.any(mass > 0):
            raise ValueError("group weights must be nonnegative and nonzero")
    try:
        with np.errstate(over="raise", invalid="raise", under="ignore"):
            centered_h = h - h.mean(axis=1, keepdims=True)
            centered_target = target - target.mean(axis=1, keepdims=True)
            design = centered_h.reshape(-1, features)
            labels = centered_target.reshape(-1)
            row_mass = np.repeat(mass / candidates, candidates)
            virtual = solve_stable_readout(
                design, np.stack((labels / 2.0, -labels / 2.0), axis=1),
                np.stack((p / 2.0, -p / 2.0)), ridge=2.0 * ridge,
                radius=None if radius is None else radius / math.sqrt(2.0),
                row_weights=2.0 * row_mass, feature_metric=feature_metric,
                storage_dtype="float64", budget_atol=atol / math.sqrt(2.0), budget_rtol=rtol)
            candidate = p.copy() if radius == 0 else virtual.field[0] - virtual.field[1]
            if storage_dtype not in ("float32", "float64"):
                raise ValueError("storage_dtype must be float32 or float64")
            stored = candidate.astype(storage_dtype)
            delta = stored.astype(np.float64) - p
            metric = None if feature_metric is None else _matrix(feature_metric, "feature_metric")
            factor = None if metric is None else np.linalg.cholesky(metric / 2.0 + metric.T / 2.0)
            z = delta if factor is None else factor.T @ delta
            norm = _norm(z)
            limit = None if radius is None else radius + atol + rtol * radius
            if radius == 0 and not np.array_equal(stored.astype(np.float64), p):
                raise StoredBudgetError("zero radius cannot represent the physical prior exactly")
            if radius is not None and norm > limit:
                raise StoredBudgetError("stored physical scorer exceeds the update budget tolerance")
            residual = design @ stored.astype(np.float64) - labels
            initial_residual = design @ p - labels
            before = 0.5 * float(row_mass @ (initial_residual ** 2))
            loss = 0.5 * float(row_mass @ (residual ** 2))
            objective = loss + 0.5 * ridge * norm ** 2
            vm = virtual.diagnostics["trust_multiplier"]
            multiplier = None if vm is None else vm / 2.0
            gradient = design.T @ (row_mass * residual)
            if factor is not None:
                gradient = np.linalg.solve(factor, gradient)
            stationarity = None if multiplier is None else _norm(gradient + (ridge + multiplier) * z)
    except (FloatingPointError, OverflowError, np.linalg.LinAlgError) as error:
        raise ValueError("shared scorer numerical scale exceeds the float64 profile") from error
    diagnostics = {
        "groups": groups, "candidates_per_group": candidates, "physical_features": features,
        "physical_scorer_rows": 1, "group_weight_sum": float(mass.sum()),
        "default_group_weights_are_mean": group_weights is None,
        "ridge": ridge, "radius": radius, "stored_metric_update_norm": norm,
        "stored_budget_limit": limit, "physical_trust_multiplier": multiplier,
        "stored_stationarity_norm": stationarity,
        "prior_weighted_half_squared_error": before,
        "stored_weighted_half_squared_error": loss,
        "stored_regularized_objective": objective, "stored_objective_decrease": before - objective,
        "stored_centered_logit_max_error": float(np.abs(residual).max()),
        "storage_dtype": storage_dtype, "replay_compute_dtype": "float64",
        "native_float32_inference_verified": False, "interval_rounding_verified": False,
        "bias_updated": False, "population_quality_evaluated": False,
        "virtual_reduction": virtual.diagnostics,
    }
    if not np.isfinite(stored).all() or any(isinstance(x, float) and not math.isfinite(x)
                                          for x in diagnostics.values()):
        raise ValueError("nonfinite physical scorer or diagnostics")
    stored.flags.writeable = False
    return SharedScorer(stored, diagnostics)
