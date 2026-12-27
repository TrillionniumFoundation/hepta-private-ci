"""Matrix-curvature gap for linearly constrained fixed-feature CE.

For F(X)=CE(X)+tr(X.T Q X)/2, Q positive definite, feasible slacks
s=b-A vec(X)>=0, multipliers nu>=0, and residual R=gradient(F)(X)+A.T nu,
the constrained global suboptimality is at most
tr(R.T Q^{-1}R)/2 + nu.T s. Column-major vectorization is assumed.

Gradient, slacks and linear adjoint must refer to the same point and objective.
This helper neither authenticates their provenance nor encloses rounding error.
"""

from dataclasses import dataclass
import math

import numpy as np

from ce_ray import NUMERICAL_SEMANTICS, _real, _scalar


@dataclass(frozen=True)
class CurvatureGap:
    gap_upper_diagnostic: float
    stationarity_term: float
    complementarity_term: float
    stationarity_residual_norm: float
    constraint_count: int
    dual_lower_diagnostic: float | None
    numerical_semantics: str = NUMERICAL_SEMANTICS


def constrained_matrix_gap(gradient, quadratic_matrix, multipliers=None,
                           constraint_slacks=None, constraint_adjoint=None,
                           primal_value=None):
    """Reject infeasible slacks or negative multipliers; return diagnostics.

    constraint_adjoint is reshape(A.T @ multipliers, order='F') with the same
    d-by-c shape as gradient. Empty constraints are supported. Q must be
    exactly symmetric as supplied; there is no silent symmetrization.
    """
    gradient = _real(gradient, 2, "gradient")
    if not all(gradient.shape):
        raise ValueError("positive gradient dimensions required")
    supplied_q = np.asarray(quadratic_matrix)
    if (supplied_q.ndim != 2
            or supplied_q.shape != (gradient.shape[0], gradient.shape[0])
            or not np.array_equal(supplied_q, supplied_q.T)):
        raise ValueError("quadratic_matrix must be square and exactly symmetric as supplied")
    q = _real(quadratic_matrix, 2, "quadratic_matrix")
    if q.shape != (gradient.shape[0], gradient.shape[0]) or not np.array_equal(q, q.T):
        raise ValueError("quadratic_matrix must be square and exactly symmetric")
    if (multipliers is None) != (constraint_slacks is None):
        raise ValueError("provide multipliers and constraint_slacks together")
    if multipliers is None:
        multipliers = np.empty(0)
        constraint_slacks = np.empty(0)
    multipliers = _real(multipliers, 1, "multipliers")
    slacks = _real(constraint_slacks, 1, "constraint_slacks")
    if multipliers.shape != slacks.shape or np.any(multipliers < 0.0) or np.any(slacks < 0.0):
        raise ValueError("matching nonnegative multipliers and feasible slacks required")
    if constraint_adjoint is None:
        if np.any(multipliers != 0.0):
            raise ValueError("nonzero multipliers require their constraint_adjoint")
        adjoint = np.zeros_like(gradient)
    else:
        adjoint = _real(constraint_adjoint, 2, "constraint_adjoint")
        if adjoint.shape != gradient.shape:
            raise ValueError("constraint_adjoint and gradient shapes differ")
        if not np.any(multipliers != 0.0) and np.any(adjoint != 0.0):
            raise ValueError("zero multipliers require a zero constraint_adjoint")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        try:
            factor = np.linalg.cholesky(q)
        except np.linalg.LinAlgError as exc:
            raise ValueError("quadratic_matrix must be positive definite") from exc
        residual = gradient + adjoint
        whitened = np.linalg.solve(factor, residual)
        stationarity = 0.5 * float(np.sum(whitened * whitened))
        complementarity = float(np.dot(multipliers, slacks))
        gap = stationarity + complementarity
        residual_norm = float(np.linalg.norm(residual))
    if not all(math.isfinite(value) for value in (stationarity, complementarity, gap, residual_norm)):
        raise FloatingPointError("nonfinite matrix-curvature gap diagnostic")
    dual_lower = None if primal_value is None else _scalar(primal_value, "primal_value") - gap
    if dual_lower is not None and not math.isfinite(dual_lower):
        raise FloatingPointError("nonfinite dual lower diagnostic")
    return CurvatureGap(gap, stationarity, complementarity, residual_norm,
                        len(multipliers), dual_lower)
