"""Preserve an affine quadratic penalty when readout coordinates change.

The public field orientation is outputs by features. Coordinate identifiers
declare compatibility; callers must establish the actual feature relation.
These finite-panel NumPy routines do not adopt a live model.
"""
from dataclasses import dataclass
import hashlib
import math
import numpy as np

from .mergeable_readout import _compress, _freeze, _matrix, _norm2, _validate


@dataclass(frozen=True)
class QuadraticPenalty:
    """Represent ||factor B - rhs||² + residual_squared, B=field.T."""

    factor: np.ndarray
    rhs: np.ndarray
    residual_squared: float
    coordinate_id: str
    penalty_id: str


def _identity(value, name):
    if not isinstance(value, str) or not value:
        raise ValueError(name + " must be a nonempty string")
    return value


def _nonnegative(value, name):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be finite and nonnegative")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(name + " must be finite and nonnegative") from exc
    if not math.isfinite(value) or value < 0:
        raise ValueError(name + " must be finite and nonnegative")
    return value


def _penalty_parts(penalty):
    if not isinstance(penalty, QuadraticPenalty):
        raise ValueError("expected QuadraticPenalty")
    c = _matrix(penalty.factor, "penalty factor")
    d = _matrix(penalty.rhs, "penalty right-hand side")
    if min(c.shape) < 1 or d.shape[0] != c.shape[0] or d.shape[1] < 2:
        raise ValueError("penalty dimensions disagree")
    _identity(penalty.coordinate_id, "penalty coordinate identity")
    _identity(penalty.penalty_id, "penalty identity")
    return c, d, _nonnegative(penalty.residual_squared, "penalty residual")


def _field(value, shape, name):
    w = _matrix(value, name)
    if w.shape != shape or not np.all(np.abs(w.mean(axis=0)) <= 1e-10):
        raise ValueError(name + " must have the expected shape and centered output gauge")
    return w


def _finite_product(a, b, name):
    try:
        with np.errstate(over="raise", invalid="raise", under="raise"):
            out = a @ b
    except FloatingPointError as exc:
        raise ValueError(name + " is outside the resolved floating-point domain") from exc
    if not np.isfinite(out).all():
        raise ValueError(name + " is nonfinite")
    return out


def _norm(a):
    scale = float(np.max(np.abs(a)))
    if scale == 0:
        return 0.0
    if not math.isfinite(scale):
        raise ValueError("nonfinite norm input")
    value = scale * float(np.linalg.norm(a / scale))
    if not math.isfinite(value) or value == 0:
        raise ValueError("norm is outside the resolved floating-point domain")
    return value


def _product(a, b):
    value = a * b
    if not math.isfinite(value) or (a != 0 and b != 0 and value == 0):
        raise ValueError("scalar product is outside the resolved floating-point domain")
    return value


def _half_energy(fit, constant):
    """Refuse positive non-normal final energy, including supplied constants."""
    try:
        total = math.fsum((_norm2(fit), constant))
    except OverflowError as exc:
        raise ValueError("objective is outside the resolved floating-point domain") from exc
    value = 0.5 * total
    if not math.isfinite(value) or (total > 0 and value < np.finfo(np.float64).tiny):
        raise ValueError("objective is outside the resolved floating-point domain")
    return value


def make_penalty(factor, prior, *, coordinate_id, penalty_id):
    """Compress ||L (B-B0)||², allowing a singular or rectangular L.

    A singular factor is a soft penalty, not a reachability constraint.
    Any deterministic control reachability constraints must be imposed separately.
    """
    c = _matrix(factor, "penalty factor")
    if min(c.shape) < 1:
        raise ValueError("empty penalty factor")
    w = _matrix(prior, "prior")
    if w.shape[0] < 2:
        raise ValueError("at least two outputs are required")
    w = _field(w, (w.shape[0], c.shape[1]), "prior")
    d = _finite_product(c, w.T, "penalty target")
    with np.errstate(over="ignore", invalid="ignore"):
        r, rhs, e = _compress(c, d)
    return QuadraticPenalty(_freeze(r), _freeze(rhs), e,
                            _identity(coordinate_id, "coordinate identity"),
                            _identity(penalty_id, "penalty identity"))


def pullback_penalty(penalty, transform, *, source_coordinate_id, target_coordinate_id):
    """Preserve the OLD penalty under B_old = transform @ B_new.

    The prior need not lie in the range of transform. Its right-hand side
    and any newly orthogonal residual are retained, including constant cost.
    """
    c, d, e = _penalty_parts(penalty)
    t = _matrix(transform, "coordinate transform")
    if penalty.coordinate_id != source_coordinate_id:
        raise ValueError("stale penalty coordinate identity")
    _identity(target_coordinate_id, "target coordinate identity")
    if target_coordinate_id == source_coordinate_id:
        raise ValueError("a new target coordinate identity is required")
    if t.shape[0] != c.shape[1] or t.shape[1] < 1:
        raise ValueError("coordinate transform dimension mismatch")
    with np.errstate(over="ignore", invalid="ignore"):
        r, rhs, extra = _compress(_finite_product(c, t, "pulled-back factor"), d)
    residual = math.fsum((e, extra))
    if not math.isfinite(residual):
        raise ValueError("nonfinite pulled-back residual")
    return QuadraticPenalty(_freeze(r), _freeze(rhs), residual,
                            target_coordinate_id, penalty.penalty_id)


def _system(summary, penalty, coordinate_id):
    r, g, _, e = _validate(summary)
    c, d, p = _penalty_parts(penalty)
    _identity(coordinate_id, "coordinate identity")
    if summary.coordinate_id != coordinate_id or penalty.coordinate_id != coordinate_id:
        raise ValueError("data and penalty must have the same current coordinates")
    if c.shape[1] != r.shape[1] or d.shape[1] != g.shape[1]:
        raise ValueError("data and penalty dimensions disagree")
    residual = math.fsum((e, p))
    if not math.isfinite(residual):
        raise ValueError("nonfinite combined residual")
    return np.vstack((r, c)), np.vstack((g, d)), residual


def metric_objective(summary, penalty, field, *, coordinate_id):
    """Evaluate the full half-squared objective, including both constants."""
    a, b, constant = _system(summary, penalty, coordinate_id)
    w = _field(field, (b.shape[1], a.shape[1]), "field")
    fit = _finite_product(a, w.T, "objective product") - b
    return _half_energy(fit, constant)


def recover_metric(summary, penalty, *, coordinate_id, anchor=None,
                   rank_policy="require_unique", rcond=None, solution_tolerance=1e-10):
    """Solve the complete quadratic in its declared numerical singular subspace.

    No normal equation or matrix inverse is formed. The default rejects loss
    of column rank. Explicit closest_anchor chooses the least Frobenius change
    from anchor among minimizers of the retained numerical singular system.
    The untruncated tangent stationarity and the full gradient are reported
    separately; minimization is restricted to the centered-output subspace.
    """
    a, b, constant = _system(summary, penalty, coordinate_id)
    shape = (b.shape[1], a.shape[1])
    before = np.zeros(shape) if anchor is None else _field(anchor, shape, "anchor")
    if rank_policy not in ("require_unique", "closest_anchor"):
        raise ValueError("unknown rank policy")
    threshold_ratio = max(a.shape) * np.finfo(float).eps if rcond is None else rcond
    threshold_ratio = _nonnegative(threshold_ratio, "rcond")
    if threshold_ratio >= 1:
        raise ValueError("rcond must be below one")
    solution_tolerance = _nonnegative(solution_tolerance, "solution tolerance")
    u, s, vh = np.linalg.svd(a, full_matrices=False)
    if not np.isfinite(s).all():
        raise ValueError("nonfinite singular spectrum")
    threshold = float(s[0]) * threshold_ratio
    keep = s > threshold
    rank = int(keep.sum())
    if rank_policy == "require_unique" and rank != a.shape[1]:
        raise ValueError("combined objective loses numerical column rank; uniqueness unresolved")
    # RHS row means remain in the actual objective after centering the solve.
    centered_rhs = b - b.mean(axis=1, keepdims=True)
    solution = np.zeros((a.shape[1], b.shape[1]))
    if rank:
        projected = _finite_product(u[:, keep].T, centered_rhs, "target projection")
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise", under="raise"):
                coordinates = projected / s[keep, None]
        except FloatingPointError as exc:
            raise ValueError("retained solution coordinates are unresolved") from exc
        solution = _finite_product(vh[keep].T, coordinates, "particular solution")
    if rank < a.shape[1]:
        null = np.linalg.qr(vh[keep].T, mode="complete")[0][:, rank:]
        component = _finite_product(null.T, before.T, "anchor null projection")
        solution = solution + _finite_product(null, component, "anchor null component")
    w = solution.T.copy()
    w -= w.mean(axis=0, keepdims=True)
    if not np.isfinite(w).all():
        raise ValueError("nonfinite recovered metric field")
    retained_error = 0.0
    if rank:
        actual = _finite_product(vh[keep], w.T, "materialized solution coordinates")
        retained_error = _norm(actual-coordinates) / max(1.0, _norm(coordinates))
        if retained_error > solution_tolerance:
            raise ValueError("materialized field loses the retained solution coordinates")
    fit = _finite_product(a, w.T, "fit product") - b
    gradient = _finite_product(a.T, fit, "stationarity product")
    tangent_gradient = gradient - gradient.mean(axis=1, keepdims=True)
    objective = _half_energy(fit, constant)
    stationarity = _norm(tangent_gradient)
    actual_delta = w - before
    if not np.isfinite(actual_delta).all() or not math.isfinite(objective):
        raise ValueError("nonfinite metric solution diagnostics")
    digest = hashlib.sha256(np.asarray(w, dtype="<f8").tobytes()).hexdigest()
    return _freeze(w), {
        "coordinate_id": coordinate_id, "penalty_id": penalty.penalty_id,
        "rank_policy": rank_policy, "numerical_rank": rank,
        "numerical_nullity": a.shape[1] - rank, "singular_threshold": threshold,
        "largest_singular_value": float(s[0]),
        "smallest_retained_singular_value": float(s[keep][-1]) if rank else None,
        "largest_discarded_singular_value": float(s[~keep][0]) if (~keep).any() else None,
        "objective": objective, "orthogonal_residual_squared": constant,
        "stationarity_residual_fro": stationarity,
        "stationarity_domain": "centered_output_tangent",
        "full_gradient_residual_fro": _norm(gradient),
        "retained_solution_relative_error": retained_error,
        "solution_tolerance": solution_tolerance,
        "actual_update_fro": _norm(actual_delta),
        "field_f64le_sha256": digest,
        "data_rows": len(summary.row_ids), "penalty_added_once": True,
        "historical_weight_recovery_claimed": False,
        "exact_rank_or_interval_enclosure_claimed": False,
    }


def metric_perturbation_bound(summary, penalty, field, *, coordinate_id,
                              design_drift_bound, target_drift_bound, evidence_scope):
    """Bound joint full-panel design/target drift of the affine quadratic.

    Bounds refer to the original stacked data AND penalty rows, before QR.
    Epsilon and eta must be externally established spectral/Frobenius bounds.
    A singular control Gramian requires separate reachability constraints.
    The legacy true_gradient_upper_bound now conservatively bounds the full
    gradient. Projected distance and gap use the centered-output tangent bound;
    raw-field bounds also account for the accepted nonzero output gauge.
    """
    a, b, constant = _system(summary, penalty, coordinate_id)
    w = _field(field, (b.shape[1], a.shape[1]), "field")
    eps = _nonnegative(design_drift_bound, "design drift bound")
    eta = _nonnegative(target_drift_bound, "target drift bound")
    _identity(evidence_scope, "full-panel evidence scope")
    singular = np.linalg.svd(a, compute_uv=False)
    if not np.isfinite(singular).all():
        raise ValueError("nonfinite singular spectrum")
    smallest = float(singular[-1]) if a.shape[0] >= a.shape[1] else 0.0
    rank_threshold = max(a.shape) * np.finfo(float).eps * float(singular[0])
    if smallest <= rank_threshold:
        raise ValueError("strong-convexity is unresolved in the numerical singular system")
    lower_singular = smallest - eps
    if lower_singular <= 0:
        raise ValueError("drift leaves no positive strong-convexity lower bound")
    fit = _finite_product(a, w.T, "bound fit") - b
    grad = _finite_product(a.T, fit, "bound gradient")
    full_zeta = _norm(grad)
    grad -= grad.mean(axis=1, keepdims=True)
    zeta = _norm(grad)
    rnorm = math.hypot(_norm(fit), math.sqrt(constant))
    wnorm = _norm(w)
    drift = math.fsum((_product(eps, rnorm),
        _product(float(singular[0])+eps, _product(eps, wnorm)+eta)))
    g, full_g = math.fsum((zeta, drift)), math.fsum((full_zeta, drift))
    mu = _product(lower_singular, lower_singular)
    if mu == 0 or not math.isfinite(mu):
        raise ValueError("strong-convexity lower bound is not representable")
    projected_distance = g / mu
    if g != 0 and projected_distance == 0:
        raise ValueError("solution bound is outside the resolved floating-point domain")
    projected_gap = _product(_product(0.5, g), projected_distance)
    # Feature-side design commutes with output centering. Its tangent gradient
    # is unchanged by projecting w; the normal component is orthogonal to every
    # centered solution and still contributes to the raw-field objective.
    gauge = _norm(np.broadcast_to(w.mean(axis=0, keepdims=True), w.shape))
    distance = math.hypot(projected_distance, gauge)
    gap = projected_gap + _product(full_g, gauge)
    if not all(math.isfinite(v) for v in (g, full_g, distance, gap, projected_gap)):
        raise ValueError("nonfinite joint perturbation diagnostic")
    return {
        "evidence_scope": evidence_scope, "design_drift_bound": eps,
        "target_drift_bound": eta, "full_residual_fro": rnorm,
        "stationarity_residual_fro": zeta, "true_gradient_upper_bound": full_g,
        "stationarity_domain": "centered_output_tangent",
        "gradient_bound_domain": "full_output_space",
        "solution_domain": "centered_output",
        "tangent_gradient_upper_bound": g,
        "full_gradient_residual_fro": full_zeta,
        "true_full_gradient_upper_bound": full_g,
        "gauge_violation_fro": gauge,
        "output_mean_tolerance": 1e-10,
        "field_evaluation_domain": "raw_supplied_field",
        "projected_solution_error_upper_bound": projected_distance,
        "projected_objective_gap_upper_bound": projected_gap,
        "strong_convexity_lower_bound": mu, "solution_error_upper_bound": distance,
        "objective_gap_upper_bound": gap, "population_claimed": False,
        "interval_rounding_enclosure_claimed": False,
    }
