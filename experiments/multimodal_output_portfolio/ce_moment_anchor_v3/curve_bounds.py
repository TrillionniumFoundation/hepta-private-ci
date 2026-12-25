"""Exact rational enclosures and a whole-risk bound for the registered laws."""

from fractions import Fraction as F
from functools import lru_cache
import math

BITS = 112
UNIT = F(1, 1 << BITS)
EXP_TAIL = F(243 * 5**41, math.factorial(41))
LOG_TAIL = 2 * F(3, 4) ** 161 / (161 * (1 - F(3, 4) ** 2))


def lower(value):
    return F((value.numerator << BITS) // value.denominator, 1 << BITS)


def exp_interval(z):
    z = F(z)
    if not -5 <= z <= 2:
        raise ValueError("Registered exponential domain")
    term, total = F(1), F(1)
    for k in range(1, 41):
        term *= z / k
        total += term
    lo = lower(total - EXP_TAIL)
    hi = lower(total + EXP_TAIL) + UNIT
    return lo, hi


def log_interval(value):
    value = F(value)
    if not F(1, 2) <= value <= 5:
        raise ValueError("Registered positive moment domain")
    y = (value - 1) / (value + 1)
    power, total = y, F(0)
    for k in range(80):
        total += lower(2 * power / (2 * k + 1))
        power *= y * y
    return total - LOG_TAIL, total + 80 * UNIT + LOG_TAIL


@lru_cache(maxsize=66)
def ce_interval(eta, action):
    eta = F(eta)
    if not 0 <= eta <= 2 or action not in (0, 1):
        raise ValueError("Registered risk and action required")
    if action == 0:
        return F(1, 2), F(1, 2)
    if eta == 0:
        return F(3, 4), F(3, 4)
    left, right = exp_interval(eta), exp_interval(-F(5, 2) * eta)
    lo = max(F(1, 2), (left[0] + right[0]) / 2)
    hi = min(F(5), (left[1] + right[1]) / 2)
    if lo > hi:
        raise ValueError("Empty outward moment interval")
    return -log_interval(hi)[1] / eta, -log_interval(lo)[0] / eta


def polynomial(coefficients, eta, action, degree):
    eta = F(eta)
    block = tuple(
        F.from_float(float(c))
        for c in coefficients[action * (degree + 1) : (action + 1) * (degree + 1)]
    )
    return sum((c * (eta / 2) ** k for k, c in enumerate(block)), F(0))


def envelopes(coefficients, degree):
    if degree not in (0, 3) or len(coefficients) != 2 * (degree + 1):
        raise ValueError("Registered coefficient dimension")
    if any(not math.isfinite(float(c)) or abs(float(c)) > 1e6 for c in coefficients):
        raise ValueError("Coefficient domain for the rounding bound")
    grid = (F(0),) if degree == 0 else tuple(F(j, 16) for j in range(33))
    result = []
    for action in (0, 1):
        block = tuple(
            F.from_float(float(c))
            for c in coefficients[action * (degree + 1) : (action + 1) * (degree + 1)]
        )
        magnitude = sum(map(abs, block), F(0))
        grid_error = F(0)
        for eta in grid:
            value = polynomial(coefficients, eta, action, degree)
            lo, hi = ce_interval(eta, action)
            grid_error = max(grid_error, abs(value - lo), abs(value - hi))
        slope = sum((F(k, 2) * abs(c) for k, c in enumerate(block)), F(0))
        truth_slope = F(0) if action == 0 else F(49, 32)
        interpolation = F(0) if degree == 0 else (slope + truth_slope) / 32
        rounding = F(1, 1 << 40) * (1 + magnitude)
        result.append(
            {
                "real_polynomial_error": grid_error + interpolation,
                "grid_interval_error": grid_error,
                "polynomial_lipschitz": slope,
                "truth_lipschitz": truth_slope,
                "floating_prediction_error": rounding,
                "actual_prediction_error": grid_error + interpolation + rounding,
                "coefficient_l1": magnitude,
            }
        )
    return tuple(result)


def encode_bound(bounds):
    return [
        {
            key: {
                "numerator": str(value.numerator),
                "denominator": str(value.denominator),
                "decimal_approximation": float(value),
            }
            for key, value in item.items()
        }
        for item in bounds
    ]
