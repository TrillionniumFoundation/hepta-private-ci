"""Positive square-root-cusp correction of fixed-grid renewal quadrature.

Reuse the parent cohort solver. Return intensity/count and labeled numerical
diagnostics only; parent mass identities do not certify the corrected curve.
"""

import math
from pathlib import Path
import sys

import numpy as np

RESEARCH = Path(__file__).resolve().parent.parent
if str(RESEARCH) not in sys.path:
    sys.path.insert(0, str(RESEARCH))

from renewal_transport import renewal_transport


def sqrt_trapezoid_errors(steps, dt):
    """Integral minus trapezoid for sqrt(t), on 0..m*dt for every m."""
    if type(steps) is not int or not 0 <= steps <= 1024:
        raise ValueError("steps must be an integer in [0,1024]")
    dt = float(dt)
    if not math.isfinite(dt) or dt <= 0:
        raise ValueError("dt must be finite and positive")
    if steps == 0:
        return np.zeros(1)
    index = np.arange(steps, dtype=float)
    increments = dt * math.sqrt(dt) / (6 * (np.sqrt(index) + np.sqrt(index + 1)) ** 3)
    result = np.r_[0.0, np.cumsum(increments)]
    if not np.isfinite(result).all() or np.any(result[1:] <= 0):
        raise ArithmeticError(
            "sqrt quadrature correction is outside the finite arithmetic domain"
        )
    return result


def _weight_plan(times, boundary, drift, sigma, refractory):
    times, boundary = (
        np.array(times, dtype=float, copy=True),
        np.array(boundary, dtype=float, copy=True),
    )
    if (
        times.ndim != 1
        or not 2 <= len(times) <= 1025
        or boundary.shape != times.shape
        or times[0] != 0
        or not np.isfinite(times).all()
        or not np.isfinite(boundary).all()
        or not np.all(np.diff(times) > 0)
    ):
        raise ValueError("finite matching paths with 1..1024 intervals are required")
    if (
        not np.isfinite([drift, sigma, refractory]).all()
        or sigma <= 0
        or refractory <= 0
    ):
        raise ValueError("finite drift and positive sigma/refractory are required")
    steps, dt = len(times) - 1, float(times[-1]) / (len(times) - 1)
    canonical = np.arange(steps + 1) * dt
    if np.max(np.abs(times - canonical)) > 64 * np.finfo(float).eps * max(1, times[-1]):
        raise ValueError("the cusp profile requires a uniform time grid")
    ratio = refractory / dt
    if not math.isfinite(ratio):
        raise ValueError("refractory/grid ratio must be finite")
    delay = int(round(ratio))
    if delay < 1 or abs(ratio - delay) > 1e-10:
        raise ValueError(
            "refractory delay must be a positive integer number of intervals"
        )
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        rates = drift - np.diff(boundary) / dt
        beta = np.zeros(steps + 1)
        beta[1:-1] = 2 * math.sqrt(2 / math.pi) * (rates[:-1] - rates[1:]) / sigma
        errors = sqrt_trapezoid_errors(steps, dt)
        count_weights = dt + beta * errors[::-1]
        count_weights[[0, -1]] = dt / 2
        upper = steps - delay
        final_weights = (
            dt + beta[:upper] * errors[upper - np.arange(upper)]
            if upper > 0
            else np.empty(0)
        )
    if not all(
        np.isfinite(value).all()
        for value in (rates, beta, count_weights, final_weights)
    ):
        raise ArithmeticError("cusp weights are not finite")
    minimum_reinjection = float(final_weights.min()) if upper > 0 else None
    if np.any(count_weights < 0) or (
        minimum_reinjection is not None and minimum_reinjection < 0
    ):
        raise ArithmeticError(
            "negative cusp-corrected quadrature weight; refine the time grid"
        )
    sufficient_ratio = float(np.max(np.maximum(-beta, 0)) * math.sqrt(dt))
    return (
        canonical,
        beta,
        errors,
        count_weights,
        delay,
        minimum_reinjection,
        sufficient_ratio,
    )


def renewal_cusp(
    times,
    boundary,
    initial_margin,
    reset_margin,
    drift,
    sigma,
    refractory,
    *,
    nodes=256,
    cutoff=4.0,
    mass_tolerance=1e-8,
):
    """Correct the fixed deterministic renewal intensity/count, without a VJP.

    All path knots are represented on the uniform grid. The sufficient weight
    condition is reported; every actually used weight must also be nonnegative.
    No clipping, active/refractory mass claim, or global second-order assertion.
    """
    (
        times,
        beta,
        errors,
        count_weights,
        delay,
        minimum_reinjection,
        sufficient_ratio,
    ) = _weight_plan(times, boundary, drift, sigma, refractory)
    parent = renewal_transport(
        times,
        boundary,
        initial_margin,
        reset_margin,
        drift,
        sigma,
        refractory,
        nodes=nodes,
        cutoff=cutoff,
        mass_tolerance=mass_tolerance,
    )
    initial, reset = (
        parent["initial_first_hit_density"],
        parent["reset_first_hit_density"],
    )
    dt, steps = float(times[1]), len(times) - 1
    intensity = np.zeros(steps + 1)
    for i in range(1, steps + 1):
        upper = i - delay
        weights = (
            dt + beta[:upper] * errors[upper - np.arange(upper)]
            if upper > 0
            else np.empty(0)
        )
        reinjection = (
            float((intensity[:upper] * weights) @ reset[delay:i, i])
            if upper > 0
            else 0.0
        )
        intensity[i] = initial[i] + reinjection
    mean_count = float(count_weights @ intensity)
    if (
        not np.isfinite(intensity).all()
        or np.any(intensity < 0)
        or not math.isfinite(mean_count)
        or mean_count < 0
    ):
        raise ArithmeticError(
            "corrected renewal output left the finite nonnegative domain"
        )
    trapezoid = float(np.trapezoid(intensity, times))
    arrays = (times, intensity, beta, errors, count_weights, parent["event_intensity"])
    for array in arrays:
        array.setflags(write=False)
    return {
        "times": times,
        "event_intensity": intensity,
        "mean_count": mean_count,
        "uncorrected_event_intensity": parent["event_intensity"],
        "uncorrected_mean_count": parent["mean_count"],
        "uncorrected_comparison_source": "Same parent cohort tables; a dependent baseline, not an independent reference.",
        "diagnostics": {
            "beta": beta,
            "sqrt_trapezoid_errors": errors,
            "count_weights": count_weights,
            "minimum_reinjection_weight": minimum_reinjection,
            "minimum_count_weight": float(count_weights.min()),
            "negative_beta_sqrt_dt": sufficient_ratio,
            "sufficient_positive_weight_condition": sufficient_ratio < 4,
            "raw_trapezoid_of_corrected_intensity": trapezoid,
            "count_cusp_correction": mean_count - trapezoid,
            "parent_cohort_table_evaluations": 1,
        },
        "scope": "Fixed calendar-time polygon and refractory delay; positive-weight cusp correction only. No independent mass certificate, new VJP or global order theorem.",
    }
