"""Identify positive drift/diffusion from two perpetual first-passage risks.

Inputs are F=P(tau<infinity), G=E[exp(-q*tau);tau<infinity], known distance x
and discount q. The strict model domain is x,q>0 and 0<G<F<1. Outputs have
last-axis order (drift, sigma). These are not finite-horizon or equity prices.
"""

import numpy as np


def _probability_logs(hit, discounted):
    hit, discounted = np.broadcast_arrays(
        np.asarray(hit, dtype=np.float64), np.asarray(discounted, dtype=np.float64)
    )
    if (
        not np.all(np.isfinite(hit))
        or not np.all(np.isfinite(discounted))
        or np.any(discounted <= 0)
        or np.any(discounted >= hit)
        or np.any(hit >= 1)
    ):
        raise ValueError("perpetual positive-drift risks require 0 < G < F < 1")
    a_log, b_log = -np.log(hit), -np.log(discounted)
    close = hit <= 2 * discounted
    ratio_delta = np.divide(
        hit - discounted, discounted, out=np.zeros_like(hit), where=close
    )
    gap = np.where(close, np.log1p(ratio_delta), b_log - a_log)
    return hit, discounted, a_log, b_log, gap


def inverse_parameters(hit, discounted, *, distance, discount):
    """Return positive (drift, sigma), broadcasting all four inputs.

    Log-domain evaluation avoids avoidable product overflow. Nonrepresentable
    positive outputs raise rather than being clipped to a different model.
    """
    _, _, a_log, b_log, gap = _probability_logs(hit, discounted)
    distance, discount, a_log, b_log, gap = np.broadcast_arrays(
        np.asarray(distance, dtype=np.float64),
        np.asarray(discount, dtype=np.float64),
        a_log,
        b_log,
        gap,
    )
    if (
        not np.all(np.isfinite(distance))
        or not np.all(np.isfinite(discount))
        or np.any(distance <= 0)
        or np.any(discount <= 0)
    ):
        raise ValueError("known distance and discount must be finite and positive")
    denominator_log = np.log(b_log) + np.log(gap)
    drift_log = np.log(discount) + np.log(distance) + np.log(a_log) - denominator_log
    sigma_log = (
        np.log(2.0) + np.log(discount) + 2 * np.log(distance) - denominator_log
    ) / 2
    with np.errstate(over="ignore", under="ignore"):
        result = np.exp(np.stack((drift_log, sigma_log), axis=-1))
    if not np.all(np.isfinite(result)) or np.any(result <= 0):
        raise ArithmeticError(
            "positive inverse parameters are not representable in binary64"
        )
    return result


def inverse_elasticity(hit, discounted):
    """Jacobian of log(drift,sigma) with respect to log(F,G)."""
    _, _, a_log, b_log, gap = _probability_logs(hit, discounted)
    drift_row = np.stack((-1 / a_log - 1 / gap, 1 / b_log + 1 / gap), axis=-1)
    sigma_row = np.stack((-0.5 / gap, 0.5 / b_log + 0.5 / gap), axis=-1)
    return np.stack((drift_row, sigma_row), axis=-2)


def inverse_jacobian(hit, discounted, *, distance, discount):
    """Absolute Jacobian; rows are (drift,sigma), columns are (F,G).

    Some valid tiny probabilities have unrepresentable absolute derivatives.
    In that case this function raises; log-coordinate elasticity remains useful.
    """
    parameters = inverse_parameters(
        hit, discounted, distance=distance, discount=discount
    )
    elasticity = inverse_elasticity(hit, discounted)
    hit, discounted = np.broadcast_arrays(
        np.asarray(hit, dtype=np.float64), np.asarray(discounted, dtype=np.float64)
    )
    risks = np.stack((hit, discounted), axis=-1)
    log_magnitude = (
        np.log(parameters)[..., :, None]
        + np.log(np.abs(elasticity))
        - np.log(risks)[..., None, :]
    )
    with np.errstate(over="ignore", under="ignore"):
        magnitude = np.exp(log_magnitude)
    if not np.all(np.isfinite(magnitude)) or np.any(magnitude == 0):
        raise ArithmeticError(
            "absolute inverse Jacobian is not representable in binary64"
        )
    return np.sign(elasticity) * magnitude


def relative_condition_number(hit, discounted):
    """Induced infinity norm for componentwise relative input/output errors."""
    return np.abs(inverse_elasticity(hit, discounted)).sum(axis=-1).max(axis=-1)
