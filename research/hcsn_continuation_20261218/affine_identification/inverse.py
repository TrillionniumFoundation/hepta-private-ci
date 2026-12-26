"""Finite-horizon four-channel inverse on the two-event zero-drift chart."""

import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import erfcinv


def risk(normalized_margin):
    w = normalized_margin
    return ((1 - w * w) * math.erfc(w / math.sqrt(2))
            + 2 * w * math.exp(-w * w / 2) / math.sqrt(2 * math.pi))


def invert(observation, horizon=0.5, reset=0.17):
    """Invert raw [C, P0, mean count, terminal rate], with explicit guards.

    The mathematical chart has x,sigma,kappa>0 and T/2 <= r < T.
    This FP64 implementation additionally requires normalized margin <= 12
    and the second-event residuals to exceed 64 eps times their parents.
    It never clips a residual into feasibility or normalizes the observations.
    """
    values = np.asarray(observation, dtype=np.float64)
    if values.shape != (4,) or not np.isfinite(values).all():
        raise ValueError("four finite raw channel values are required")
    if not math.isfinite(horizon) or not math.isfinite(reset) or min(horizon, reset) <= 0:
        raise ValueError("positive finite horizon and known reset are required")
    call, put, mean, rate = values
    if call <= 0 or not 0 < put < 1:
        raise ValueError("call must be positive and C1 risk strictly between zero and one")
    if put < risk(12.0):
        raise ValueError("risk outside the declared FP64 inverse chart")
    w = brentq(lambda value: risk(value) - put, 0.0, 12.0,
               xtol=5e-15, rtol=4 * np.finfo(float).eps)
    u = w * math.sqrt(horizon)
    first_count = math.erfc(w / math.sqrt(2))
    first_rate = w * math.exp(-w * w / 2) / (horizon * math.sqrt(2 * math.pi))
    second_count, second_rate = mean - first_count, rate - first_rate
    eps_guard = 64 * np.finfo(float).eps
    if not eps_guard * max(abs(mean), abs(first_count)) < second_count < 1:
        raise ValueError("second count is infeasible or unresolved at FP64 precision")
    if second_rate <= eps_guard * max(abs(rate), abs(first_rate)):
        raise ValueError("second rate is infeasible or unresolved at FP64 precision")
    v = math.sqrt(2) * float(erfcinv(second_count))
    phi = math.exp(-v * v / 2) / math.sqrt(2 * math.pi)
    duration = v * phi / second_rate
    offset = v * math.sqrt(duration) - u
    domain_residual = max(0.0, duration - horizon / 2)
    if duration <= 0 or domain_residual > 256 * np.finfo(float).eps * horizon:
        raise ValueError("observations are outside the two-event refractory chart")
    if offset <= 0:
        raise ValueError("observations imply a nonpositive reset-to-diffusion ratio")
    sigma = reset / offset
    x = u * sigma
    parameters = np.array([x, sigma, horizon - duration, call / (x * x)])
    if not np.isfinite(parameters).all() or np.any(parameters <= 0):
        raise ValueError("inverse produced nonfinite or nonpositive parameters")
    return parameters, {"normalized_margin": w, "second_count": second_count,
                        "second_rate": second_rate, "remaining_duration": duration,
                        "two_event_roundoff_residual": domain_residual,
                        "reset_over_sigma": offset}


def determinant(parameters, horizon=0.5, reset=0.17):
    """Exact determinant of d(C,P0,M,J)/d(x,sigma,r,kappa) in this chart."""
    x, sigma, refractory, kappa = np.asarray(parameters, dtype=np.float64)
    if min(x, sigma, kappa, reset, horizon) <= 0 or not horizon / 2 <= refractory < horizon:
        raise ValueError("parameters are outside the two-event chart")
    u, duration = x / sigma, horizon - refractory
    v = (u + reset / sigma) / math.sqrt(duration)
    phi = math.exp(-v * v / 2) / math.sqrt(2 * math.pi)
    risk_u = -2 * u * math.erfc(u / math.sqrt(2 * horizon)) / horizon
    two_by_two = 2 * v * phi * phi / duration ** 2.5
    return -x * x * risk_u * two_by_two * reset / sigma ** 3
