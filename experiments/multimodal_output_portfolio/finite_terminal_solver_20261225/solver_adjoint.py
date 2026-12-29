"""Finite-iteration reverse mode, separately from conditional stationary calculus."""
from dataclasses import dataclass
import numpy as np
import solver_kernel as kernel
from solver_problem import ETA


@dataclass(frozen=True)
class FiniteBars:
    owner: object
    initial: np.ndarray
    law_logits: np.ndarray
    support: np.ndarray
    coefficients: np.ndarray
    diagnostics: dict


def finite_pullback(result, bars):
    result.validate()
    if bars.owner is not result:
        raise ValueError("Cotangent must belong to this exact finite execution")
    if bars.values.shape != result.final.value.shape or bars.outputs.shape != result.final.point.shape:
        raise ValueError("Finite cotangent shape mismatch")
    if not np.all(np.isfinite(bars.values)) or not np.all(np.isfinite(bars.outputs)):
        raise ValueError("Nonfinite finite execution cotangent")
    final = kernel.pullback(result.final, bars.values, np.zeros_like(result.final.point))
    point = final.point+bars.outputs
    logit_bar, support_bar, coefficient_bar = (final.law_logits.copy(), final.support.copy(),
                                                final.coefficients.copy())
    alpha = result.admission["alpha"]
    for cache in reversed(result.evaluations[:-1]):
        local = kernel.pullback(cache, np.zeros_like(cache.value), kernel.multiply(alpha, point))
        point = kernel.multiply(1-alpha, point)+local.point
        logit_bar += local.law_logits
        support_bar += local.support
        coefficient_bar += local.coefficients
    if not all(np.all(np.isfinite(value)) for value in (point, logit_bar, support_bar, coefficient_bar)):
        raise FloatingPointError("A complete finite-loop cotangent became nonfinite")
    n, c, k, _ = result.problem.shape
    return FiniteBars(result, point, logit_bar, support_bar, coefficient_bar,
        {"finite_iteration_gradient": True, "exact_stationary_envelope_substituted": False,
         "reverse_kernel_calls": result.plan.steps+1,
         "reverse_support_visits": n*c*k*(result.plan.steps+1),
         "initial_cotangent_requires_caller_chain_only_when_initial_is_external": True,
         "guard_scope": "explicit credit products; not a complete IEEE error certificate"})


@dataclass(frozen=True)
class StationaryLinearization:
    problem: object
    point: np.ndarray
    law_logits: np.ndarray
    support: np.ndarray
    coefficients: np.ndarray
    residual_squared: np.ndarray
    linear_residual_max: float
    exact_stationary_point_certified: bool = False
    finite_iteration_gradient: bool = False


def stationary_output_linearization(problem, point, output_bar):
    """Conditional IFT operator at a supplied point, never a stationarity certificate."""
    cache = kernel.evaluate(problem, point)
    output_bar = np.asarray(output_bar, dtype=np.float64)
    if output_bar.shape != cache.point.shape or not np.all(np.isfinite(output_bar)):
        raise ValueError("Invalid stationary-output cotangent")
    centered = problem.support[:, None, :, :]-cache.target_mean[:, :, None, :]
    covariance = np.einsum("nck,ncki,nckj->ncij", cache.posterior, centered, centered)
    d = problem.shape[3]
    matrix = np.eye(d)+2*ETA*covariance*problem.weights[None, None, None, :]
    transpose = np.swapaxes(matrix, -1, -2)
    dual = np.linalg.solve(transpose, output_bar[..., None])[..., 0]
    linear_error = float(np.max(abs(np.einsum("ncij,ncj->nci", transpose, dual)-output_bar)))
    local = kernel.pullback(cache, np.zeros_like(cache.value), dual)
    residual = kernel.weighted_squared_norm(cache.point-cache.target_mean, problem.weights)
    return StationaryLinearization(problem, cache.point, local.law_logits, local.support,
                                   local.coefficients, residual, linear_error)
