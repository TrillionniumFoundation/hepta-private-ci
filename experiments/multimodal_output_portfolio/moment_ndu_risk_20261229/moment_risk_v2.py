"""Opt-in V2 scalar moment-value numerics; V1 and its qualifications are unchanged.

Only DriverV2/from_moments_v2 are covered. No variance aggregation, gradient,
monotonicity gate, probability API, or policy admission is supplied here.
Inputs are finite real scalars converted to binary64. Required coefficients,
variance/dt, penalty, RHS, nonzero root and diagnostic residual must be
representable; otherwise ValueError is raised. Exact rational intermediates
prevent overflow before cancellation. Transcendentals remain binary64, so
the reported residual is not a certificate covering their rounding error.
"""
from dataclasses import dataclass, field
from fractions import Fraction
import math
from numbers import Real
import sys

__all__ = ("DriverV2", "from_moments_v2")

_MAX = Fraction(sys.float_info.max)
_LOG_TWO = math.log(2.0)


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


def _representable(value, name):
    if abs(value) > _MAX:
        raise ValueError(f"{name}: binary64 range exceeded")
    result = float(value)
    if not math.isfinite(result) or (value != 0 and result == 0.0):
        raise ValueError(f"{name}: nonzero binary64 representation unavailable")
    return result


@dataclass(frozen=True)
class DriverV2:
    """Finite coefficients for the explicitly versioned scalar value map."""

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
        coefficients = {
            "_a": 1 + dt * rho,
            "_b": dt * curvature,
            "_lower": 1 + dt * (rho - curvature),
            "_upper": 1 + dt * (rho + curvature),
        }
        for name, value in coefficients.items():
            _representable(value, name)
            object.__setattr__(self, name, value)


def _kappa(magnitude):
    """Return a binary64-transcendental approximation to |u|-logcosh(u)."""
    x = Fraction(magnitude)
    if magnitude < 1.0:
        half_sinh = math.sinh(0.5 * magnitude)
        logcosh = math.log1p(2.0 * half_sinh * half_sinh)
        return x - Fraction(logcosh)
    decay = math.exp(-magnitude)
    return Fraction(_LOG_TWO - math.log1p(decay * decay))


def _h(value, driver):
    x = Fraction(value)
    correction = driver._b * _kappa(abs(value))
    if value >= 0.0:
        return driver._upper * x - correction
    return driver._lower * x - correction


def _outward(value, lower):
    result = float(value)
    rounded = Fraction(result)
    if (lower and rounded > value) or (not lower and rounded < value):
        result = math.nextafter(result, -math.inf if lower else math.inf)
    if not math.isfinite(result):
        raise ValueError("finite root bracket unavailable")
    return result


def _midpoint(lo, hi):
    # Root brackets never cross zero. Their width cannot overflow; replacing
    # this with the same expression on arbitrary opposite-sign bounds is unsafe.
    if not (lo <= hi) or lo < 0.0 < hi:
        raise ValueError("ordered same-sign root bracket required")
    return lo + (hi - lo) * 0.5


def _inverse_h(rhs, driver):
    if rhs == 0.0:
        return 0.0, 0.0
    target = Fraction(rhs)
    divisor = driver._upper if rhs > 0.0 else driver._lower
    lo = _outward(target / divisor, True)
    hi = _outward(target / driver._a, False)
    for _ in range(2150):
        mid = _midpoint(lo, hi)
        if mid == lo or mid == hi:
            break
        if _h(mid, driver) < target:
            lo = mid
        else:
            hi = mid
    else:
        raise ValueError("binary64 root bracket did not converge")
    value = min((lo, hi), key=lambda u: abs(_h(u, driver) - target))
    if value == 0.0:
        raise ValueError("nonzero root underflows the supported binary64 domain")
    residual = abs(_h(value, driver) - target)
    if residual > _MAX:
        raise ValueError("residual exceeds binary64 range")
    rounded = float(residual)
    if Fraction(rounded) < residual:
        rounded = math.nextafter(rounded, math.inf)
    if not math.isfinite(value) or not math.isfinite(rounded):
        raise ValueError("nonfinite root or residual")
    return value, rounded


def from_moments_v2(mean, variance, driver, reward=0.0):
    """Return finite V2 value diagnostics or explicitly reject the numeric domain.

    The RHS is rounded once after exact products/sums of finite input floats
    and the rounded square-root scale. The residual is rounded upward for
    the approximate H evaluation at that rounded RHS; it does not include
    square-root/logarithm errors or estimation errors in the supplied moments.
    """
    if not isinstance(driver, DriverV2):
        raise ValueError("explicit DriverV2 required; no implicit V1 migration")
    mean = _scalar(mean, "mean")
    variance = _scalar(variance, "variance")
    reward = _scalar(reward, "reward")
    if variance < 0:
        raise ValueError("nonnegative variance required")
    scaled = _representable(Fraction(variance) / Fraction(driver.dt), "variance/dt")
    scale = math.sqrt(1.0 + scaled)
    if not math.isfinite(scale):
        raise ValueError("finite risk scale unavailable")
    penalty = Fraction(driver.beta) * Fraction(variance) / (Fraction(scale) + 1)
    penalty_float = _representable(penalty, "penalty")
    rhs_exact = Fraction(mean) + Fraction(driver.dt) * Fraction(reward) - penalty
    rhs = _representable(rhs_exact, "implicit RHS")
    value, residual = _inverse_h(rhs, driver)
    return {
        "schema": "hepta.moment-risk-numerics.v2",
        "value": value, "implicit_residual": residual, "rhs": rhs,
        "risk_scale": scale, "mean": mean, "variance": variance,
        "penalty": penalty_float,
    }

