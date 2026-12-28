"""Cold affine renewal density and separately evaluated probability masses.

Exact real-arithmetic formulas use positive cohorts in binary64. Pointwise
reset-location derivatives are not exposed: the density has a cusp there.
"""

import math

import numpy as np

from .operator import hit_and_survival


def _parameters(initial_margin, reset_margin, drift, sigma, refractory, horizon, max_terms):
    original = (initial_margin, reset_margin, drift, sigma, refractory, horizon)
    if any(np.ndim(v) != 0 or getattr(v, "requires_grad", False) for v in original):
        raise ValueError("ordinary scalar affine parameters required")
    x0, xr, a, sigma, r, horizon = map(float, original)
    if (not all(math.isfinite(v) for v in (x0, xr, a, sigma, r, horizon))
            or min(x0, xr, sigma, r) <= 0 or horizon < 0
            or type(max_terms) is not int or max_terms < 1):
        raise ValueError("finite affine parameters, positive margins/diffusion/delay required")
    ratio = horizon / r
    if not math.isfinite(ratio) or ratio > max_terms:
        raise MemoryError("affine state exceeds the explicit cohort budget")
    return x0, xr, a, sigma, r, horizon


def _positions(values):
    y = np.asarray(values, dtype=float)
    if not np.isfinite(y).all() or np.any(y < 0):
        raise ValueError("finite nonnegative density positions required")
    return y


def _killed(y, x, a, sigma, duration):
    scale = sigma * math.sqrt(duration)
    with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
        log_free = (-0.5 * ((y - x - a * duration) / scale) ** 2
                    - np.log(scale) - 0.5 * np.log(2 * np.pi))
        return np.exp(log_free) * (-np.expm1(-2 * (x / scale) * (y / scale)))


def released_cohort(positions, hit_distance, reset_margin, drift, sigma, duration):
    """Integral of f_A(s) K_(duration-s)(xr,y), without subtracting kernels."""
    y = _positions(positions)
    A, xr, a, sigma, duration = map(float, (hit_distance, reset_margin, drift, sigma, duration))
    if (not all(math.isfinite(v) for v in (A, xr, a, sigma, duration))
            or min(A, xr, sigma) <= 0):
        raise ValueError("positive finite cohort distances and diffusion required")
    flat, result = y.reshape(-1), np.zeros(y.size)
    if duration > 0:
        lower = flat <= xr
        result[lower] = _killed(flat[lower], A + xr, a, sigma, duration)
        upper = flat[~lower]
        scale = sigma * math.sqrt(duration)
        with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
            log_free = (-0.5 * ((upper - A - xr - a * duration) / scale) ** 2
                        - np.log(scale) - 0.5 * np.log(2 * np.pi))
            log_image = -2 * (A / scale) * ((upper - xr) / scale)
            positive_factor = -np.expm1(-2 * (xr / scale) * ((A + upper) / scale))
            result[~lower] = np.exp(log_free + log_image) * positive_factor
    if not np.isfinite(result).all() or np.any(result < 0):
        raise ArithmeticError("cohort density left its finite nonnegative domain")
    return result.reshape(y.shape)


def density(positions, initial_margin, reset_margin, drift, sigma, refractory,
            horizon, max_terms=4096):
    """Active density for positive time; time zero has a unit initial atom."""
    x0, xr, a, sigma, r, horizon = _parameters(
        initial_margin, reset_margin, drift, sigma, refractory, horizon, max_terms)
    y = _positions(positions)
    if horizon == 0:
        raise ValueError("zero horizon contains an initial atom; use masses()")
    result = _killed(y, x0, a, sigma, horizon)
    for j in range(1, math.floor(horizon / r) + 1):
        duration = horizon - j * r
        if duration > 0:
            result = result + released_cohort(y, x0 + (j-1) * xr, xr, a, sigma, duration)
    if not np.isfinite(result).all() or np.any(result < 0):
        raise ArithmeticError("active density left its finite nonnegative domain")
    return result


def _probabilities(distance, duration, a, sigma):
    x, t = np.broadcast_arrays(np.asarray(distance, dtype=float), np.asarray(duration, dtype=float))
    hit, survival = np.zeros_like(x), np.ones_like(x)
    live = t > 0
    if np.any(live):
        hit[live], survival[live] = hit_and_survival(x[live], a, sigma, t[live])
    return hit, survival


def _positive_difference(larger_hit, larger_survival, smaller_hit, smaller_survival):
    return np.where(larger_hit <= 0.5, larger_hit - smaller_hit,
                    smaller_survival - larger_survival)


def masses(initial_margin, reset_margin, drift, sigma, refractory, horizon, max_terms=4096):
    """Separate active/refractory sums: no clipping or normalization to one."""
    x0, xr, a, sigma, r, horizon = _parameters(
        initial_margin, reset_margin, drift, sigma, refractory, horizon, max_terms)
    k = np.arange(math.floor(horizon / r) + 1, dtype=float)
    duration = horizon - k * r
    k, duration = k[duration > 0], duration[duration > 0]
    distance = x0 + k * xr
    hit, survival = _probabilities(distance, duration, a, sigma)
    older_hit, older_survival = _probabilities(distance, duration - r, a, sigma)
    refractory_terms = _positive_difference(hit, survival, older_hit, older_survival)
    j = np.arange(1, math.floor(horizon / r) + 1, dtype=float)
    active_duration = horizon - j * r
    j, active_duration = j[active_duration > 0], active_duration[active_duration > 0]
    before_distance = x0 + (j-1) * xr
    entered_hit, entered_survival = _probabilities(before_distance, active_duration, a, sigma)
    exited_hit, exited_survival = _probabilities(before_distance + xr, active_duration, a, sigma)
    active_terms = _positive_difference(entered_hit, entered_survival, exited_hit, exited_survival)
    initial_survival = float(_probabilities(np.array([x0]), np.array([horizon]), a, sigma)[1][0])
    active, refractory_mass = initial_survival + float(active_terms.sum()), float(refractory_terms.sum())
    if (not all(np.isfinite(v).all() for v in (active_terms, refractory_terms))
            or not all(math.isfinite(v) for v in (active, refractory_mass))
            or np.any(active_terms < -1e-12) or np.any(refractory_terms < -1e-12)):
        raise ArithmeticError("affine mass evaluation left its finite probability domain")
    return {"active_mass": active, "refractory_mass": refractory_mass,
            "balance_defect": active + refractory_mass - 1,
            "initial_survival": initial_survival, "active_cohort_masses": active_terms,
            "active_cohort_indices": j.astype(int), "refractory_event_masses": refractory_terms,
            "refractory_event_indices": k.astype(int) + 1,
            "initial_atom": {"position": x0, "mass": 1.0} if horizon == 0 else None,
            "scope": "cold homogeneous affine renewal and fixed positive relative reset margin"}
