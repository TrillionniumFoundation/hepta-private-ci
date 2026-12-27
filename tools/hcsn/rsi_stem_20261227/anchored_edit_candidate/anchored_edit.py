"""FP64 candidates for finite-anchor-preserving edits of fixed-feature heads.

Columns are examples. H0: (d, n0), H1: (d, n1), R: (m, n1).
The returned delta has shape (m, d). No model or input array is mutated.
"""
from dataclasses import asdict, dataclass
from numbers import Real
import numpy as np


@dataclass(frozen=True)
class Tolerances:
    """Absolute residual/anchor tolerances use the caller's head-output units."""
    rank_atol: float = 0.0
    rank_rtol: float | None = None
    residual_atol: float = 1e-10
    residual_rtol: float = 1e-10
    anchor_atol: float = 1e-10
    optimality_atol: float = 1e-10
    optimality_rtol: float = 1e-9

    def __post_init__(self):
        for name, value in asdict(self).items():
            if name == "rank_rtol" and value is None:
                continue
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
                raise ValueError(name + " must be a finite nonnegative real scalar")
            try:
                converted = float(value)
            except (ValueError, OverflowError) as error:
                raise ValueError(name + " is outside float64 scalar range") from error
            if not np.isfinite(converted) or converted < 0:
                raise ValueError(name + " must be a finite nonnegative real scalar")
            object.__setattr__(self, name, converted)


@dataclass(frozen=True)
class EditCandidate:
    """A rejected candidate never exposes a delta that could be applied."""
    accepted: bool
    delta: np.ndarray | None
    diagnostics: dict


def _matrix(value, name):
    original = np.asarray(value)
    if original.ndim != 2 or original.dtype.kind not in "fiu":
        raise ValueError(name + " must be a two-dimensional real numeric array")
    converted = np.array(original, dtype=np.float64, copy=True)
    if not np.isfinite(converted).all():
        raise ValueError(name + " must contain only finite values after FP64 conversion")
    return converted, str(original.dtype)


def _finite(value, name):
    if not np.isfinite(value).all():
        raise FloatingPointError(name + " is not finite in float64")
    return value


def _fro(matrix):
    if matrix.size == 0:
        return 0.0
    scale = float(np.max(np.abs(matrix)))
    if scale == 0.0:
        return 0.0
    return float(_finite(scale * np.sqrt(np.sum((matrix / scale) ** 2)), "Frobenius norm"))


def _maxabs(matrix):
    return float(np.max(np.abs(matrix))) if matrix.size else 0.0


def _project_left(matrix, old_basis):
    if old_basis.shape[1] == matrix.shape[0]:
        return np.zeros_like(matrix)
    result = matrix.copy()
    for _ in range(2):
        result -= old_basis @ (old_basis.T @ result)
    return _finite(result, "projected feature matrix")


def _project_right(matrix, old_basis):
    if old_basis.shape[1] == matrix.shape[1]:
        return np.zeros_like(matrix)
    result = matrix.copy()
    for _ in range(2):
        result -= (result @ old_basis) @ old_basis.T
    return _finite(result, "projected head matrix")


def _rank_info(singular, shape, reference_scale, tolerance):
    # A nonzero machine floor prevents retaining projector cancellation noise.
    floor = np.finfo(np.float64).eps * max(*shape, 1)
    requested = tolerance.rank_rtol
    relative = max(floor, floor if requested is None else float(requested))
    cutoff = float(_finite(tolerance.rank_atol + relative * reference_scale, "rank cutoff"))
    retained = singular > cutoff
    rank = int(retained.sum())
    return retained, dict(rank=rank, maximum_possible_rank=min(shape),
                          absolute_cutoff=cutoff, requested_rtol=requested,
                          effective_rtol=relative, machine_rtol_floor=floor,
                          reference_scale=float(reference_scale),
                          largest_singular_value=float(singular[0]) if singular.size else 0.0,
                          smallest_retained_singular_value=float(singular[retained][-1]) if rank else None,
                          largest_discarded_singular_value=float(singular[~retained][0]) if (~retained).any() else None,
                          retained_condition_number=float(singular[0] / singular[retained][-1]) if rank else None,
                          strict_rank_rule="singular_value > absolute_cutoff")


def _prepare(old_keys, new_keys, residual, bias_mode, tolerance):
    if not isinstance(tolerance, Tolerances):
        raise TypeError("tolerances must be a Tolerances instance")
    h0, dtype0 = _matrix(old_keys, "old_keys")
    h1, dtype1 = _matrix(new_keys, "new_keys")
    target, dtype_r = _matrix(residual, "residual")
    if h0.shape[0] == 0 or h1.shape[0] != h0.shape[0]:
        raise ValueError("old_keys and new_keys must have the same positive feature dimension")
    if target.shape[0] == 0 or target.shape[1] != h1.shape[1]:
        raise ValueError("residual must have positive output dimension and one column per new key")
    if bias_mode not in ("none", "last_row_one"):
        raise ValueError("bias_mode must be 'none' or 'last_row_one'")
    if bias_mode == "last_row_one" and (not np.all(h0[-1] == 1.0) or not np.all(h1[-1] == 1.0)):
        raise ValueError("last_row_one requires an exact final row of ones in both key matrices")
    diagnostics = dict(schema="hepta.hcsn.anchored-linear-edit-candidate.v1",
                       compute_dtype="float64", output_dtype="float64",
                       input_dtypes=dict(old_keys=dtype0, new_keys=dtype1, residual=dtype_r),
                       shapes=dict(old_keys=list(h0.shape), new_keys=list(h1.shape), residual=list(target.shape)),
                       feature_contract="One fixed feature map and identical normalization; examples are columns.",
                       bias_mode=bias_mode, bias_penalized=bias_mode == "last_row_one",
                       tolerances=asdict(tolerance), applied_to_model=False,
                       actual_anchor_change=None, actual_new_residual=None,
                       preservation_scope="Declared finite anchors after explicit FP64 conversion; no guarantee outside these anchors.",
                       rank_semantics="Declared numerical ranks; original matrices are checked again before acceptance.")
    return h0, h1, target, diagnostics


def _decompose(h0, h1, tolerance, diagnostics):
    d = h0.shape[0]
    old_u, old_s, old_vh = np.linalg.svd(h0, full_matrices=False)
    del old_vh
    _finite(old_s, "old singular values")
    old_keep, old_info = _rank_info(old_s, h0.shape, float(old_s[0]) if old_s.size else 0.0, tolerance)
    q = old_u[:, old_keep]
    del old_u
    diagnostics["old_anchor_rank"] = old_info
    diagnostics["available_feature_dimension"] = d - old_info["rank"]
    if old_info["rank"] == d:
        projected = np.zeros_like(h1)
        u = np.empty((d, 0), dtype=np.float64)
        singular = np.empty(0, dtype=np.float64)
        vh = np.empty((0, h1.shape[1]), dtype=np.float64)
    else:
        projected = _project_left(h1, q)
        u, singular, vh = np.linalg.svd(projected, full_matrices=False)
    _finite(singular, "projected singular values")
    # Original input scale prevents treating projector cancellation as signal.
    scale = max(_fro(h1), float(singular[0]) if singular.size else 0.0)
    keep, new_info = _rank_info(singular, projected.shape, scale, tolerance)
    new_info["reference_scale_rule"] = "max(Frobenius(original new_keys), largest singular value of projected keys)"
    diagnostics["projected_new_rank"] = new_info
    diagnostics["projected_new_frobenius"] = _fro(projected)
    diagnostics["explicit_square_projector_constructed"] = False
    diagnostics["explicit_new_example_projector_constructed"] = False
    return q, u, singular, vh, keep


def _finish(delta, h0, h1, target, tolerance, diagnostics, mode, ridge):
    _finite(delta, "candidate delta")
    anchor_change = _finite(delta @ h0, "original anchor change")
    new_error = _finite(delta @ h1 - target, "original new-target residual")
    diagnostics["delta_frobenius"] = _fro(delta)
    diagnostics["actual_anchor_change"] = dict(frobenius=_fro(anchor_change), max_abs=_maxabs(anchor_change),
                                               acceptance_limit=tolerance.anchor_atol)
    diagnostics["actual_new_residual"] = dict(frobenius=_fro(new_error), max_abs=_maxabs(new_error))
    if diagnostics["actual_anchor_change"]["frobenius"] > tolerance.anchor_atol:
        diagnostics["status"] = "rejected_original_anchor_preservation"
        return EditCandidate(False, None, diagnostics)
    if mode == "hard":
        limit = float(_finite(tolerance.residual_atol + tolerance.residual_rtol * _fro(target), "new residual tolerance"))
        diagnostics["actual_new_residual"]["acceptance_limit"] = limit
        if diagnostics["actual_new_residual"]["frobenius"] > limit:
            diagnostics["status"] = "rejected_original_new_target_residual"
            return EditCandidate(False, None, diagnostics)
    else:
        fit = 0.5 * diagnostics["actual_new_residual"]["frobenius"] ** 2
        regularizer = 0.5 * ridge * diagnostics["delta_frobenius"] ** 2
        _finite(np.array([fit, regularizer, fit + regularizer]), "ridge objective")
        diagnostics["objective"] = dict(half_squared_new_residual=fit,
                                        half_lambda_squared_delta_norm=regularizer, total=fit + regularizer)
        if diagnostics["projected_stationarity"]["frobenius"] > diagnostics["projected_stationarity"]["acceptance_limit"]:
            diagnostics["status"] = "rejected_projected_stationarity"
            return EditCandidate(False, None, diagnostics)
    diagnostics["status"] = "accepted_with_declared_numerical_tolerances"
    delta.setflags(write=False)
    return EditCandidate(True, delta, diagnostics)


def _numerical_failure(diagnostics, error):
    diagnostics["status"] = "rejected_numerical_failure"
    diagnostics["failure"] = type(error).__name__ + ": " + str(error)
    return EditCandidate(False, None, diagnostics)


def hard_edit(old_keys, new_keys, residual, *, bias_mode="none", tolerances=None):
    """Return the minimum-Frobenius hard edit, or reject inconsistency.

    A = (I - H0 H0^dagger) H1. Test R = R A^dagger A and form
    delta = R A^dagger using compact SVD and declared numerical rank.
    Final gates use original H0 and H1, not just retained SVD parts.
    """
    tolerance = Tolerances() if tolerances is None else tolerances
    h0, h1, target, diagnostics = _prepare(old_keys, new_keys, residual, bias_mode, tolerance)
    diagnostics["mode"] = "hard_minimum_frobenius"
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            q, u, singular, vh, keep = _decompose(h0, h1, tolerance, diagnostics)
            vr = vh[keep].T
            coefficients = target @ vr
            compatibility = _finite(target - coefficients @ vr.T, "compatibility residual")
            limit = float(_finite(tolerance.residual_atol + tolerance.residual_rtol * _fro(target), "compatibility tolerance"))
            diagnostics["hard_feasibility"] = dict(residual_frobenius=_fro(compatibility), max_abs=_maxabs(compatibility),
                                                    acceptance_limit=limit, condition="R = R A^dagger A at declared numerical rank",
                                                    decision_semantics="Numerical consistency within the reported tolerance, not symbolic exact equality")
            if _fro(compatibility) > limit:
                diagnostics["status"] = "rejected_infeasible_new_constraints"
                return EditCandidate(False, None, diagnostics)
            delta = (coefficients / singular[keep]) @ u[:, keep].T
            delta = _project_right(delta, q)
            diagnostics["minimum_norm_certificate"] = dict(
                solution_rule="R V_retained diag(1/s_retained) U_retained^T; projection onto retained old nullspace",
                outside_retained_new_span_frobenius=_fro(delta - (delta @ u[:, keep]) @ u[:, keep].T),
                scope="Unique exact minimum norm for a consistent declared-rank problem; FP64 residuals and original anchors are separately gated.")
            return _finish(delta, h0, h1, target, tolerance, diagnostics, "hard", None)
    except (np.linalg.LinAlgError, FloatingPointError, OverflowError) as error:
        return _numerical_failure(diagnostics, error)


def ridge_edit(old_keys, new_keys, residual, ridge, *, bias_mode="none", tolerances=None):
    """Minimize 0.5||delta H1-R||_F^2 + 0.5*ridge*||delta||_F^2
    subject to delta H0=0. Positive ridge penalizes augmented bias too.

    All singular values of projected new keys enter the smooth filter.
    The hard new-key rank cutoff is diagnostic only in this solver.
    """
    if isinstance(ridge, (bool, np.bool_)) or not isinstance(ridge, Real):
        raise ValueError("ridge must be a finite positive scalar")
    try:
        ridge = float(ridge)
    except (ValueError, OverflowError) as error:
        raise ValueError("ridge is outside float64 scalar range") from error
    if not np.isfinite(ridge) or ridge <= 0:
        raise ValueError("ridge must be a finite positive scalar")
    tolerance = Tolerances() if tolerances is None else tolerances
    h0, h1, target, diagnostics = _prepare(old_keys, new_keys, residual, bias_mode, tolerance)
    diagnostics.update(mode="ridge_with_old_anchor_constraint", ridge=ridge,
                       new_singular_value_truncation=False,
                       objective_rule="0.5 * ||delta @ H1 - R||_F^2 + 0.5 * lambda * ||delta||_F^2")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            q, u, singular, vh, _ = _decompose(h0, h1, tolerance, diagnostics)
            root_lambda = np.sqrt(ridge)
            scale = np.maximum(singular, root_lambda)
            s_scaled = singular / scale
            lambda_scaled = root_lambda / scale
            gain = (s_scaled / (s_scaled ** 2 + lambda_scaled ** 2)) / scale
            delta = ((target @ vh.T) * gain) @ u.T
            delta = _project_right(delta, q)
            error = _finite(delta @ h1 - target, "new-target residual")
            gradient = _finite(error @ h1.T + ridge * delta, "ridge gradient")
            projected_gradient = _project_right(gradient, q)
            stationarity_scale = _fro(error) * _fro(h1) + ridge * _fro(delta)
            limit = _finite(tolerance.optimality_atol + tolerance.optimality_rtol * stationarity_scale,
                            "stationarity tolerance")
            diagnostics["projected_stationarity"] = dict(frobenius=_fro(projected_gradient), max_abs=_maxabs(projected_gradient),
                                                          reference_scale=stationarity_scale, acceptance_limit=float(limit),
                                                          rule="((delta @ H1 - R) @ H1.T + lambda * delta) P = 0")
            return _finish(delta, h0, h1, target, tolerance, diagnostics, "ridge", ridge)
    except (np.linalg.LinAlgError, FloatingPointError, OverflowError) as error:
        return _numerical_failure(diagnostics, error)
