"""Compile two interior cost coordinates of a fixed binary sensing Cell.
Known observation law and editable design costs are required. All arithmetic
here is binary64; the caller validates with the fixed original forward solver.
"""
import math
from numbers import Real


def finite(name, value):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(name + ": finite real required")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(name + ": finite real required")
    return value


def h(prior):
    s = abs(2.0 * prior - 1.0)
    return s * (math.log1p(s) - math.log1p(-s))


def h_prime(prior):
    return (2.0 * (math.log(prior) - math.log1p(-prior))
            - 1.0 / prior + 1.0 / (1.0 - prior))


def compile_interior(*, mu, sigma, c, prior, target_confidence,
                     target_expected_seconds, u_min=0.0, u_max=4.0):
    """Select eta/r from a boundary and an expected physical duration.

    This is not historical-parameter recovery from a realized binary output.
    No rate clipping is permitted: strict interior feasibility is required.
    """
    names = ("mu", "sigma", "c", "prior", "target_confidence",
             "target_expected_seconds", "u_min", "u_max")
    raw = (mu, sigma, c, prior, target_confidence,
           target_expected_seconds, u_min, u_max)
    mu, sigma, c, prior, b, duration, u_min, u_max = [
        finite(name, value) for name, value in zip(names, raw)]
    if mu <= 0 or sigma <= 0 or c < 0:
        raise ValueError("positive signal/noise and nonnegative fixed c required")
    if not 0.0 <= u_min < u_max:
        raise ValueError("nonempty bounded control interval required")
    if not 0.5 < b < 1.0:
        raise ValueError("symmetric upper boundary must lie in (1/2,1)")
    if not 1.0 - b < prior < b:
        raise ValueError("prior must be strictly inside the continuation region")
    if duration <= 0:
        raise ValueError("target expected duration must be positive")
    k = 2.0 * mu / sigma
    k_squared = k * k
    hp = h_prime(b)
    if not math.isfinite(k_squared) or k_squared <= 0 or hp <= 0:
        raise ArithmeticError("signal scale or boundary slope not representable")
    information_cost = k_squared / (2.0 * hp)
    excess_cost = information_cost - c
    if not math.isfinite(excess_cost) or excess_cost <= 0:
        raise ValueError("target boundary incompatible with positive eta and r")
    delta_h = h(b) - h(prior)
    effort = 2.0 * delta_h / k_squared
    rate = effort / duration
    if not all(math.isfinite(x) and x > 0 for x in (delta_h, effort, rate)):
        raise ArithmeticError("positive effort or rate not representable")
    if not u_min < rate < u_max:
        raise ValueError("target duration requires a non-interior control rate")
    eta = excess_cost * rate / 2.0
    r = excess_cost / rate
    expected_cost = information_cost * effort
    value = b - expected_cost
    if not all(math.isfinite(x) for x in
               (information_cost, eta, r, expected_cost, value)):
        raise ArithmeticError("compiled fields or modeled cost not representable")
    if eta <= 0 or r <= 0:
        raise ArithmeticError("compiled positive field underflow")
    return {
        "schema": "hepta.controlled-belief.interior-inverse.v1",
        "parameters": {"mu": mu, "sigma": sigma, "c": c, "eta": eta, "r": r,
                       "u_min": u_min, "u_max": u_max},
        "target": {"prior": prior, "confidence": b,
                   "expected_seconds": duration},
        "predicted": {"rate": rate, "information_cost": information_cost,
                      "expected_effort": effort, "expected_cost": expected_cost,
                      "value": value},
        "scope": "binary64 parameter candidate for the fixed known-law Cell",
        "historical_weight_recovery": False,
        "external_cost_reduction_claimed": False,
        "model_forward_performed": False,
    }
