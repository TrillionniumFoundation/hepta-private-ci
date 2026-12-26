"""Outward-rounded stationary reset-QVI boundary enclosures.

Inputs denote their exact binary64 values. This independent reference path
includes geometry, root and final binary64 conversion error. It uses Python's
documented Decimal arithmetic contract; it is not a fast training kernel.
"""

from decimal import (Context, Decimal, DecimalException, ROUND_CEILING,
                     ROUND_FLOOR, ROUND_HALF_EVEN, Subnormal, Underflow)
import math
import time


class DomainError(ValueError):
    """The input is outside the stated physical or numerical contract."""


class PrecisionUnavailable(DomainError):
    """The bounded precision/iteration budget did not prove the requested error."""


class Arithmetic:
    def __init__(self, precision):
        self.precision = precision
        self.down = Context(prec=precision, rounding=ROUND_FLOOR)
        self.up = Context(prec=precision, rounding=ROUND_CEILING)
        self.near = Context(prec=precision, rounding=ROUND_HALF_EVEN)
        for ctx in (self.down, self.up, self.near):
            ctx.traps[Underflow] = True
            ctx.traps[Subnormal] = True

    def point(self, value):
        if isinstance(value, float):
            value = Decimal.from_float(value)
        elif not isinstance(value, Decimal):
            value = Decimal(value)
        return Interval(self, value, value)

    def interval(self, low, high):
        return Interval(self, low, high)


class Interval:
    def __init__(self, arithmetic, low, high):
        if not low.is_finite() or not high.is_finite() or low > high:
            raise PrecisionUnavailable("Nonfinite or unordered interval")
        self.a, self.low, self.high = arithmetic, low, high

    def _other(self, value):
        if not isinstance(value, Interval):
            return self.a.point(value)
        if value.a is not self.a:
            raise DomainError("Intervals from different precision contexts")
        return value

    def __add__(self, other):
        other = self._other(other)
        return Interval(self.a, self.a.down.add(self.low, other.low),
                        self.a.up.add(self.high, other.high))

    __radd__ = __add__

    def __neg__(self):
        return Interval(self.a, self.high.copy_negate(), self.low.copy_negate())

    def __sub__(self, other):
        return self + (-self._other(other))

    def __rsub__(self, other):
        return self._other(other) - self

    def __mul__(self, other):
        other = self._other(other)
        pairs = [(x, y) for x in (self.low, self.high)
                 for y in (other.low, other.high)]
        return Interval(self.a, min(self.a.down.multiply(x, y) for x, y in pairs),
                        max(self.a.up.multiply(x, y) for x, y in pairs))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self._other(other)
        if other.low <= 0 <= other.high:
            raise PrecisionUnavailable("Interval division crosses zero")
        one = Decimal(1)
        inverse = Interval(self.a, self.a.down.divide(one, other.high),
                           self.a.up.divide(one, other.low))
        return self * inverse

    def __rtruediv__(self, other):
        return self._other(other) / self

    def positive(self):
        return Interval(self.a, max(Decimal(0), self.low),
                        max(Decimal(0), self.high))

    def sqrt(self):
        if self.low < 0:
            raise PrecisionUnavailable("Square root interval crosses zero")
        lower = self.a.near.sqrt(self.low)
        upper = self.a.near.sqrt(self.high)
        return Interval(self.a, Decimal(0) if self.low == 0 else self.a.near.next_minus(lower),
                        Decimal(0) if self.high == 0 else self.a.near.next_plus(upper))

    def exp(self):
        # e > 2 and 2**4 > 10 prove exp(-4p) < 10**(-p).
        # This analytic enclosure avoids treating underflow as exact zero.
        p = self.a.precision + 20
        cutoff = Decimal(-4 * p)
        tiny = Decimal((0, (1,), -p))
        if self.high <= cutoff:
            return Interval(self.a, Decimal(0), tiny)
        low = (Decimal(0) if self.low <= cutoff else
               self.a.near.next_minus(self.a.near.exp(self.low)))
        high = self.a.near.next_plus(self.a.near.exp(self.high))
        return Interval(self.a, max(Decimal(0), low), high)

    def strings(self):
        return [str(self.low), str(self.high)]


PARAMETERS = ("drift", "diffusion", "discount", "refractory", "reset_level",
              "reward_slope", "event_cost")


def _inputs(physics, center, atol, rtol):
    try:
        values = {key: float(physics[key]) for key in PARAMETERS}
        center, atol, rtol = float(center), float(atol), float(rtol)
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise DomainError("Invalid boundary input") from error
    if not all(math.isfinite(x) for x in (*values.values(), center, atol, rtol)):
        raise DomainError("All boundary inputs and tolerances must be finite")
    if any(values[key] <= 0 for key in
           ("diffusion", "discount", "refractory", "reward_slope", "event_cost")):
        raise DomainError("Diffusion, discount, refractory, slope and cost must be positive")
    if atol <= 0 or rtol < 0:
        raise DomainError("A positive absolute and nonnegative relative tolerance are required")
    return values, center, atol, rtol


def _geometry(arithmetic, physics, center):
    p = {key: arithmetic.point(value) for key, value in physics.items()}
    mu, sigma, rho, refractory, reset, slope, cost = (p[k] for k in PARAMETERS)
    variance = sigma * sigma
    discriminant = (mu * mu + 2 * variance * rho).sqrt()
    decay = ((mu + discriminant) / variance if physics["drift"] >= 0
             else 2 * rho / (discriminant - mu))
    q = (-(rho * refractory)).exp()
    epsilon = 1 - q
    if epsilon.low <= 0 or decay.low <= 0:
        raise PrecisionUnavailable("Geometry cannot be separated from zero at this precision")
    h = reset - arithmetic.point(center) + mu / rho
    delta = epsilon * (1 + decay * h) + decay * rho * cost / slope
    return reset, decay, q, epsilon, delta


def _surplus(point):
    if point.low < 0:
        raise DomainError("Surplus root coordinate must be nonnegative")
    return point + (-point).exp() - 1


def _enclose_at_precision(physics, center, atol, rtol, precision, max_iterations):
    a = Arithmetic(precision)
    H, lam, q, eps, delta = _geometry(a, physics, center)
    linear = delta / eps
    if delta.high <= 0:
        low, high = linear.low, linear.high
    else:
        low = linear.low if delta.low < 0 else delta.low
        high = min(linear.high, (delta + q).high)
    if low > high:
        raise PrecisionUnavailable("Analytic root interval is not ordered")
    initial = [str(low), str(high)]
    previous = None
    for iteration in range(max_iterations + 1):
        root = a.interval(low, high)
        boundary = H - root / lam
        midpoint = a.near.divide(a.near.add(boundary.low, boundary.high), Decimal(2))
        value = float(midpoint)
        if not math.isfinite(value):
            raise PrecisionUnavailable("The requested boundary has no finite binary64 representative")
        error = boundary - a.point(value)
        radius = max(error.low.copy_abs(), error.high.copy_abs())
        allowed = a.point(atol) + a.point(rtol) * a.point(abs(value))
        if radius <= allowed.low:
            positive_root = root.positive()
            denominator = eps + q * (1 - (-positive_root).exp())
            derivative = eps / denominator
            derivative = a.interval(max(eps.low, derivative.low),
                                    min(Decimal(1), derivative.high))
            regime = ("positive_gap" if delta.low > 0 else
                      "immediate_cycle" if delta.high < 0 else "seam_enclosed")
            return {"boundary": value, "boundary_interval": boundary.strings(),
                    "absolute_error_upper": str(radius),
                    "requested_error_lower": str(allowed.low),
                    "center_derivative_interval": derivative.strings(),
                    "root_interval": root.strings(), "initial_root_interval": initial,
                    "delta_interval": delta.strings(), "lambda_interval": lam.strings(),
                    "epsilon_interval": eps.strings(), "regime": regime,
                    "precision_digits": precision, "root_iterations": iteration,
                    "within_requested_tolerance": True}
        if iteration == max_iterations:
            break
        mid = a.near.divide(a.near.add(low, high), Decimal(2))
        if mid == low or mid == high:
            break
        residual = eps * a.point(mid) + q * _surplus(a.point(max(Decimal(0), mid))) - delta
        if residual.high < 0:
            low = mid
        elif residual.low > 0:
            high = mid
        else:
            # g' >= epsilon bounds all possible exact roots around mid.
            r = a.up.divide(max(residual.low.copy_abs(), residual.high.copy_abs()), eps.low)
            low = max(low, a.down.subtract(mid, r))
            high = min(high, a.up.add(mid, r))
        now = (low, high)
        if now == previous:
            break
        previous = now
    raise PrecisionUnavailable("Root/representation error exceeds tolerance at this precision")


def boundary_map(physics, center, *, absolute_tolerance=1e-12,
                 relative_tolerance=1e-13, precisions=(64, 128, 256),
                 max_iterations=256):
    """Return a finite point and an outward enclosure or raise explicitly.

    The tolerance is |point - exact_boundary| <= atol + rtol*|point|.
    Center derivatives are enclosed, not represented by an unqualified point.
    No input parameter, model domain, prior evidence or native solver is changed.
    """
    physics, center, atol, rtol = _inputs(physics, center, absolute_tolerance,
                                        relative_tolerance)
    if (not isinstance(precisions, (tuple, list)) or not precisions
            or any(isinstance(p, bool) or not isinstance(p, int) or not 24 <= p <= 1024
                   for p in precisions)
            or list(precisions) != sorted(set(precisions))):
        raise DomainError("Precision levels must be strictly increasing integers in [24,1024]")
    if (isinstance(max_iterations, bool) or not isinstance(max_iterations, int)
            or not 1 <= max_iterations <= 4096):
        raise DomainError("Root iteration budget must be an integer in [1,4096]")
    started = time.perf_counter()
    attempts = []
    for precision in precisions:
        try:
            result = _enclose_at_precision(physics, center, atol, rtol,
                                           precision, max_iterations)
            result.update({"attempts": attempts + [{"precision": precision, "accepted": True}],
                           "wall_seconds": time.perf_counter() - started,
                           "input_semantics": "Exact finite binary64 physical parameters and center",
                           "arithmetic_basis": "Decimal directed basic operations; neighboring correctly-rounded sqrt/exp",
                           "scope": "Stationary scalar boundary and center derivative only"})
            return result
        except (PrecisionUnavailable, DecimalException, OverflowError) as error:
            attempts.append({"precision": precision, "accepted": False,
                             "reason": type(error).__name__ + ": " + str(error)})
    raise PrecisionUnavailable("No accepted enclosure within budget: " + repr(attempts))
