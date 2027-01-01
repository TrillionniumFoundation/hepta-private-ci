"""Opt-in, slower Decimal reference path for the scalar moment-value equation.

Finite binary64 inputs and conservative representability checks are retained.
800 decimal digits are used before rounding the displayed RHS and root. This
is not a proof of correctly rounded answers throughout the accepted domain.
The residual is an upward-rounded Decimal diagnostic at the returned float,
against the unrounded Decimal RHS; Decimal/transcendental error is not bounded
by that diagnostic. No aggregation, gradient, probability or policy API exists.
"""
from dataclasses import dataclass, field
from decimal import Context, Decimal, DecimalException, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import math
from numbers import Real
import sys

__all__ = ("DriverV3", "from_moments_v3")

_PRECISION = 800
_CONTEXT = Context(prec=_PRECISION, rounding=ROUND_HALF_EVEN)
_MAX = Fraction(sys.float_info.max)
_D_MAX = Decimal.from_float(sys.float_info.max)


def _scalar(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name}: finite real scalar required")
    try:
        value = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name}: binary64 representation unavailable") from exc
    if not math.isfinite(value):
        raise ValueError(f"{name}: finite binary64 value required")
    return value


def _finite_fraction(value, name):
    if abs(value) > _MAX:
        raise ValueError(f"{name}: binary64 range exceeded")
    result = float(value)
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise ValueError(f"{name}: nonzero binary64 representation unavailable")
    return result


def _finite_decimal(value, name):
    if not value.is_finite() or abs(value) > _D_MAX:
        raise ValueError(f"{name}: finite binary64 range exceeded")
    result = float(value)
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise ValueError(f"{name}: nonzero binary64 representation unavailable")
    return result


def _decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


@dataclass(frozen=True)
class DriverV3:
    """Explicit 800-digit reference driver; no implicit V1/V2 conversion."""

    dt: float = 0.5
    rho: float = 0.4
    curvature: float = 0.15
    beta: float = 0.3
    _a: Fraction = field(init=False, repr=False)
    _b: Fraction = field(init=False, repr=False)
    _lower: Fraction = field(init=False, repr=False)
    _upper: Fraction = field(init=False, repr=False)

    def __post_init__(self):
        for name in ("dt", "rho", "curvature", "beta"):
            object.__setattr__(self, name, _scalar(getattr(self, name), name))
        if not (self.dt > 0 and self.rho >= self.curvature >= 0 and self.beta >= 0):
            raise ValueError("dt>0, rho>=curvature>=0, beta>=0 required")
        dt, rho, curvature = map(Fraction, (self.dt, self.rho, self.curvature))
        values = {"_a": 1 + dt * rho, "_b": dt * curvature,
                  "_lower": 1 + dt * (rho - curvature),
                  "_upper": 1 + dt * (rho + curvature)}
        for name, value in values.items():
            _finite_fraction(value, name)
            object.__setattr__(self, name, value)


def _h(value, a, b, lower, upper, log_two):
    if not b:
        return a * value
    x = abs(value)
    if x < 1:
        half_sinh = ((x / 2).exp() - (-x / 2).exp()) / 2
        logcosh = (1 + 2 * half_sinh * half_sinh).ln()
        return a * value + b * logcosh
    # The omitted tail is below exp(-3200); b <= binary64_max/2.
    tail = Decimal(0) if x > 2 * _PRECISION else (1 + (-2 * x).exp()).ln()
    kappa = log_two - tail
    return (upper if value >= 0 else lower) * value - b * kappa


def _outward(value, lower):
    result = float(value)
    exact = Decimal.from_float(result)
    if (lower and exact > value) or (not lower and exact < value):
        result = math.nextafter(result, -math.inf if lower else math.inf)
    if not math.isfinite(result):
        raise ValueError("finite root bracket unavailable")
    return result


def _inverse(rhs, a, b, lower, upper, log_two):
    if not rhs:
        return 0.0
    if not b:
        return _finite_decimal(rhs / a, "nonzero root")
    lo = _outward(rhs / (upper if rhs > 0 else lower), True)
    hi = _outward(rhs / a, False)
    for _ in range(2150):
        if not lo <= hi or lo < 0 < hi:
            raise ValueError("ordered same-sign root bracket required")
        mid = lo + (hi - lo) * 0.5
        if mid == lo or mid == hi:
            break
        if _h(Decimal.from_float(mid), a, b, lower, upper, log_two) < rhs:
            lo = mid
        else:
            hi = mid
    else:
        raise ValueError("reference root bracket did not converge")
    if lo == hi:
        value = lo
    else:
        midpoint = (Fraction(lo) + Fraction(hi)) / 2
        sign = _h(_decimal(midpoint), a, b, lower, upper, log_two) - rhs
        value = hi if sign < 0 else lo if sign > 0 else float(midpoint)
    if not math.isfinite(value) or value == 0:
        raise ValueError("nonzero root underflows the supported binary64 domain")
    return value


def _upward(value):
    if not value.is_finite() or value < 0 or value > _D_MAX:
        raise ValueError("diagnostic residual outside finite binary64 range")
    result = float(value)
    if Decimal.from_float(result) < value:
        result = math.nextafter(result, math.inf)
    if not math.isfinite(result):
        raise ValueError("diagnostic residual outside finite binary64 range")
    return result


def from_moments_v3(mean, variance, driver, reward=0.0):
    """Solve the 800-digit reference equation; round only displayed fields.

    Nonzero quantities rounding to zero are rejected, including exact zero-risk
    linear roots at both signed half-min-subnormal ties. Nonlinear rounding is
    decided with the finite-precision Decimal equation, not certified as exact.
    The displayed rhs/penalty/scale cannot reconstruct all internal precision.
    """
    if not isinstance(driver, DriverV3):
        raise ValueError("explicit DriverV3 required")
    mean, variance, reward = (_scalar(v, n) for v, n in
                              ((mean, "mean"), (variance, "variance"), (reward, "reward")))
    if variance < 0:
        raise ValueError("nonnegative variance required")
    ratio = Fraction(variance) / Fraction(driver.dt)
    _finite_fraction(ratio, "variance/dt")
    try:
        with localcontext(_CONTEXT):
            a, b, lower, upper = map(_decimal, (driver._a, driver._b,
                                               driver._lower, driver._upper))
            log_two = Decimal(2).ln()
            scale = (1 + _decimal(ratio)).sqrt()
            penalty = _decimal(Fraction(driver.beta) * Fraction(variance)) / (scale + 1)
            penalty_float = _finite_decimal(penalty, "penalty")
            linear_rhs = Fraction(mean) + Fraction(driver.dt) * Fraction(reward)
            rhs = _decimal(linear_rhs) - penalty
            rhs_float = _finite_decimal(rhs, "implicit RHS")
            if not driver._b and (not driver.beta or not variance):
                value = _finite_fraction(linear_rhs / driver._a, "nonzero root")
            else:
                value = _inverse(rhs, a, b, lower, upper, log_two)
            residual = abs(_h(Decimal.from_float(value), a, b, lower, upper, log_two) - rhs)
            return {"schema": "hepta.moment-risk-numerics.v3", "value": value,
                    "implicit_residual": _upward(residual), "rhs": rhs_float,
                    "rhs_display_rounding_error": _upward(abs(Decimal.from_float(rhs_float) - rhs)),
                    "risk_scale": _finite_decimal(scale, "risk scale"),
                    "mean": mean, "variance": variance, "penalty": penalty_float,
                    "working_precision_decimal_digits": _PRECISION,
                    "residual_scope": "Decimal H versus unrounded Decimal RHS; not an error certificate"}
    except DecimalException as exc:
        raise ValueError("800-digit reference arithmetic unavailable for this input") from exc
