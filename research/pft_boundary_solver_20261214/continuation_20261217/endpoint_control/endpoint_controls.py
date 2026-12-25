"""Stable binary64 reference controls for declared endpoint models (v2).

This selects controls under a declared dynamics and L2 objective, not historical
weights or an unspecified FBSDE boundary function. V1 sources and receipts are
separate immutable evidence. Specific cancellation and intermediate-overflow
defects are repaired here; exact real arithmetic for every input is not claimed.
NumericalRangeError is distinct from mathematical UnreachableEndpoints.
Nonzero scalar results that round to zero or infinity are range failures.
The v1 homogeneous 64-eps near-collinearity convention is retained. Distinct
scalar endpoints or radii that collapse under the coordinate transform are
reported as NumericalRangeError, independently of that angular convention.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
import numpy as np


class UnreachableEndpoints(ValueError):
    """The endpoints cannot be joined in the declared mathematical class."""


class NumericalRangeError(ArithmeticError):
    """An admissible mathematical request exceeds this numerical reference."""


_LOG2 = math.log(2.0)


def _input_float(value, label):
    try:
        result = float(value)
    except OverflowError as exc:
        raise NumericalRangeError(label + " exceeds binary64 range") from exc
    if result == 0 and value != 0:
        raise NumericalRangeError(label + " underflows binary64")
    if not math.isfinite(result):
        raise ValueError(label + " must be finite")
    return result


def _horizon(value):
    value = _input_float(value, "horizon")
    if value <= 0:
        raise ValueError("the horizon must be finite and positive")
    return value


def _time(value, horizon):
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= horizon:
        raise ValueError("time must be inside the declared horizon")
    return value


def _vector(value):
    result = np.asarray(value, dtype=np.float64)
    if result.ndim != 1 or result.size == 0 or not np.all(np.isfinite(result)):
        raise ValueError("endpoints must be nonempty finite real vectors")
    return result.copy()


def _finite_array(value, label):
    if not np.all(np.isfinite(value)):
        raise NumericalRangeError(label + " exceeds binary64 range")
    return value


def _muldiv(numerators, denominators=(), label="scalar result"):
    """Finite product/quotient with exponent bookkeeping, not unsafe products."""
    values = tuple(float(v) for v in numerators)
    divisors = tuple(float(v) for v in denominators)
    if any(not math.isfinite(v) for v in values + divisors):
        raise NumericalRangeError(label + " has a nonfinite factor")
    if any(v == 0 for v in divisors):
        raise NumericalRangeError(label + " has a zero divisor")
    if any(v == 0 for v in values):
        return 0.0
    mantissa, exponent, sign = 1.0, 0, 1.0
    for value in values:
        if value < 0:
            sign = -sign
        fraction, shift = math.frexp(abs(value))
        mantissa *= fraction
        mantissa, renormalize = math.frexp(mantissa)
        exponent += shift + renormalize
    for value in divisors:
        if value < 0:
            sign = -sign
        fraction, shift = math.frexp(abs(value))
        mantissa /= fraction
        mantissa, renormalize = math.frexp(mantissa)
        exponent += renormalize - shift
    try:
        result = math.ldexp(sign * mantissa, exponent)
    except OverflowError as exc:
        raise NumericalRangeError(label + " overflows binary64") from exc
    if not math.isfinite(result) or result == 0:
        raise NumericalRangeError(label + " is outside nonzero binary64 range")
    return result


def _energy(displacements, horizon):
    length = math.hypot(*displacements)
    return _muldiv((length, length), (2.0, horizon), "minimum energy")


def _signed_exp(sign, log_absolute, label):
    if sign == 0:
        return 0.0
    if not math.isfinite(log_absolute):
        raise NumericalRangeError(label + " has an unrepresentable logarithm")
    try:
        result = math.exp(log_absolute)
    except OverflowError as exc:
        raise NumericalRangeError(label + " overflows binary64") from exc
    if not math.isfinite(result) or result == 0:
        raise NumericalRangeError(label + " is outside nonzero binary64 range")
    return math.copysign(result, sign)


def _logcosh(value):
    value = abs(value)
    return value + math.log1p(math.exp(-2 * value)) - _LOG2


def _logsinh_abs(value):
    value = abs(value)
    if value == 0:
        return -math.inf
    return value + math.log(-math.expm1(-2 * value)) - _LOG2


def _log_sinhc(value):
    """log(sinh(value)/value), including its continuous value at zero."""
    value = abs(value)
    if value < 1e-3:
        square = value * value
        return math.log1p(square * (1 / 6 + square * (1 / 120 + square / 5040)))
    return _logsinh_abs(value) - math.log(value)


def _logadd(left, right):
    if left == -math.inf:
        return right
    if right == -math.inf:
        return left
    high, low = max(left, right), min(left, right)
    return high + math.log1p(math.exp(low - high))


def _log_sinh_fraction(fraction, distance):
    """log(sinh(fraction*distance)/sinh(distance)), fraction in [0,1]."""
    if fraction == 0:
        return -math.inf
    if fraction == 1:
        return 0.0
    if distance < 1e-3:
        return math.log(fraction) + _log_sinhc(fraction * distance) - _log_sinhc(distance)
    argument = fraction * distance
    if argument == 0:
        return math.log(fraction) + math.log(distance) - _logsinh_abs(distance)
    return ((fraction - 1) * distance + math.log(-math.expm1(-2 * argument))
            - math.log(-math.expm1(-2 * distance)))


def _asinh_exp(log_value, label):
    """asinh(exp(log_value)), avoiding a huge intermediate exponential."""
    if log_value >= 0:
        return log_value + math.log1p(math.sqrt(1 + math.exp(-2 * log_value)))
    return math.asinh(_signed_exp(1, log_value, label))


def _shared_distance(scale, shift):
    if shift == 0:
        return abs(math.log(scale))
    first, second = abs(scale - 1), abs(shift)
    log_first = math.log(first) if first else -math.inf
    log_norm = 0.5 * _logadd(2 * log_first, 2 * math.log(second))
    log_radius = log_norm - _LOG2 - 0.5 * math.log(scale)
    if log_radius < -20:
        # 2*asinh(r)=2*r to below binary64 relative precision in this range.
        return _signed_exp(1, log_radius + _LOG2, "shared geodesic distance")
    return 2 * _asinh_exp(log_radius, "shared geodesic distance")


def _shared_theta0(scale, shift):
    if shift == 0:
        return 0.0
    # Exact rational values of the provided binary64 coefficients, only during
    # construction; they avoid c*c/M*M overflow and near-unit cancellation.
    m, c = Fraction.from_float(scale), Fraction.from_float(shift)
    numerator = m * m - 1 - c * c
    if numerator == 0:
        return 0.0
    ratio = abs(numerator) / (2 * m * abs(c))
    log_ratio = math.log(ratio.numerator) - math.log(ratio.denominator)
    value = _asinh_exp(log_ratio, "shared control offset")
    return math.copysign(value, 1 if numerator > 0 else -1)


def _exprel(value):
    if value == 0:
        return 1.0
    try:
        return math.expm1(value) / value
    except OverflowError as exc:
        raise NumericalRangeError("homogeneous flow exceeds binary64 range") from exc


@dataclass(frozen=True)
class HomogeneousPath:
    """Minimum energy for h'=A*h, with the v1 near-collinearity convention."""

    x: np.ndarray
    y: np.ndarray
    horizon: float
    u0: np.ndarray
    tangent0: np.ndarray
    log_radius0: float
    radial_displacement: float
    angular_displacement: float
    antipodal: bool
    zero_path: bool

    @classmethod
    def from_endpoints(cls, x, y, horizon=1.0):
        x, y, horizon = _vector(x), _vector(y), _horizon(horizon)
        if x.shape != y.shape:
            raise ValueError("endpoint dimensions differ")
        r0, r1 = math.hypot(*x), math.hypot(*y)
        if not math.isfinite(r0) or not math.isfinite(r1):
            raise NumericalRangeError("endpoint norms exceed binary64 range")
        if r0 == 0 and r1 == 0:
            return cls(x, y, horizon, np.zeros_like(x), np.zeros_like(x),
                       0.0, 0.0, 0.0, False, True)
        if r0 == 0 or r1 == 0:
            raise UnreachableEndpoints("finite-L2 homogeneous flow preserves nonzero states")
        u0, u1 = x / r0, y / r1
        cosine = float(np.clip(u0 @ u1, -1.0, 1.0))
        tangent = u1 - cosine * u0
        tangent -= u0 * float(u0 @ tangent)
        sine = math.hypot(*tangent)
        antipodal = False
        if sine <= 64 * np.finfo(np.float64).eps:
            if cosine >= 0:
                angle, tangent = 0.0, np.zeros_like(x)
            else:
                if x.size == 1:
                    raise UnreachableEndpoints("a scalar homogeneous flow preserves sign")
                tangent = np.zeros_like(x)
                tangent[int(np.argmin(np.abs(u0)))] = 1.0
                tangent -= u0 * float(u0 @ tangent)
                tangent /= math.hypot(*tangent)
                angle, antipodal = math.pi, True
        else:
            tangent /= sine
            angle = math.atan2(sine, cosine)
        log_radius0 = math.log(r0)
        radial_displacement = math.log(r1) - log_radius0
        if r0 != r1 and radial_displacement == 0:
            raise NumericalRangeError("distinct radii collapse under the log coordinate transform")
        return cls(x, y, horizon, u0, tangent, log_radius0,
                   radial_displacement, angle, antipodal, False)

    @property
    def radial_rate(self):
        return _muldiv((self.radial_displacement,), (self.horizon,), "radial control rate")

    @property
    def angular_rate(self):
        return _muldiv((self.angular_displacement,), (self.horizon,), "angular control rate")

    @property
    def energy(self):
        return _energy((self.radial_displacement, self.angular_displacement), self.horizon)

    def frame(self, time):
        fraction = _time(time, self.horizon) / self.horizon
        angle = self.angular_displacement * fraction
        cosine, sine = math.cos(angle), math.sin(angle)
        return (cosine * self.u0 + sine * self.tangent0,
                -sine * self.u0 + cosine * self.tangent0)

    def _radius(self, time):
        fraction = _time(time, self.horizon) / self.horizon
        return _signed_exp(1, self.log_radius0 + self.radial_displacement * fraction,
                           "homogeneous state radius")

    def state(self, time):
        time = _time(time, self.horizon)
        if self.zero_path:
            return np.zeros_like(self.x)
        direction, _ = self.frame(time)
        return _finite_array(self._radius(time) * direction, "homogeneous state")

    def state_derivative(self, time):
        time = _time(time, self.horizon)
        if self.zero_path:
            return np.zeros_like(self.x)
        direction, tangent = self.frame(time)
        with np.errstate(over="ignore", invalid="ignore"):
            value = self._radius(time) * (self.radial_rate * direction + self.angular_rate * tangent)
        return _finite_array(value, "homogeneous state derivative")

    def control(self, time):
        direction, tangent = self.frame(time)
        with np.errstate(over="ignore", invalid="ignore"):
            value = np.outer(self.radial_rate * direction + self.angular_rate * tangent, direction)
        return _finite_array(value, "homogeneous control")

    def costate(self, time):
        time = _time(time, self.horizon)
        if self.zero_path:
            return np.zeros_like(self.x)
        direction, tangent = self.frame(time)
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            value = -(self.radial_rate * direction + self.angular_rate * tangent) / self._radius(time)
        return _finite_array(value, "homogeneous costate")

    def flow(self, time):
        """Return F(time), applying the SAME control to every initial state."""
        fraction = _time(time, self.horizon) / self.horizon
        identity = np.eye(self.x.size)
        if self.zero_path:
            return identity
        radial = self.radial_displacement * fraction
        angular = self.angular_displacement * fraction
        expansion = _signed_exp(1, radial, "homogeneous flow scale")
        if self.angular_displacement == 0:
            projection = np.outer(self.u0, self.u0)
            return _finite_array((identity - projection) + expansion * projection,
                                 "homogeneous flow")
        cosine, sine = math.cos(angular), math.sin(angular)
        rotation = np.array([[cosine, -sine], [sine, cosine]])
        triangular = np.array([[expansion, angular * _exprel(radial)], [0.0, 1.0]])
        basis = np.column_stack((self.u0, self.tangent0))
        with np.errstate(over="ignore", invalid="ignore"):
            value = (identity - basis @ basis.T) + basis @ (rotation @ triangular) @ basis.T
        return _finite_array(value, "homogeneous flow")


@dataclass(frozen=True)
class AffineScalarPath:
    """Minimum energy for h'=a*h+b with one specified scalar endpoint pair."""

    x: float
    y: float
    horizon: float
    z0: float
    z1: float

    @classmethod
    def from_endpoints(cls, x, y, horizon=1.0):
        x = _input_float(x, "initial endpoint")
        y = _input_float(y, "final endpoint")
        horizon = _horizon(horizon)
        z0, z1 = math.asinh(x), math.asinh(y)
        if x != y and z0 == z1:
            raise NumericalRangeError("distinct endpoints collapse under the asinh coordinate transform")
        return cls(x, y, horizon, z0, z1)

    @property
    def displacement(self):
        return self.z1 - self.z0

    @property
    def speed(self):
        return _muldiv((self.displacement,), (self.horizon,), "affine control speed")

    @property
    def energy(self):
        return _energy((self.displacement,), self.horizon)

    def _coordinate(self, time):
        fraction = _time(time, self.horizon) / self.horizon
        return (1 - fraction) * self.z0 + fraction * self.z1

    def state(self, time):
        time = _time(time, self.horizon)
        if time == 0:
            return self.x
        if time == self.horizon:
            return self.y
        coordinate = self._coordinate(time)
        if coordinate == 0:
            return 0.0
        return _signed_exp(coordinate, _logsinh_abs(coordinate), "affine state")

    def state_derivative(self, time):
        coordinate = self._coordinate(time)
        if self.displacement == 0:
            return 0.0
        return _signed_exp(self.displacement,
                           math.log(abs(self.displacement)) - math.log(self.horizon)
                           + _logcosh(coordinate), "affine state derivative")

    def _speed_sech(self, coordinate):
        if self.displacement == 0:
            return 0.0
        return _signed_exp(self.displacement,
                           math.log(abs(self.displacement)) - math.log(self.horizon)
                           - _logcosh(coordinate), "affine translation control")

    def control(self, time):
        coordinate = self._coordinate(time)
        return (_muldiv((self.displacement, math.tanh(coordinate)),
                        (self.horizon,), "affine scale control"),
                self._speed_sech(coordinate))

    def costate(self, time):
        return -self._speed_sech(self._coordinate(time))

    def flow(self, time):
        """Return (M,c), sending every initial scalar q to M*q+c."""
        time = _time(time, self.horizon)
        if time == 0 or self.displacement == 0:
            return 1.0, 0.0
        fraction = time / self.horizon
        delta = self.displacement * fraction
        coordinate = (1 - fraction) * self.z0 + fraction * self.z1
        log_denominator = _logcosh(self.z0)
        scale = _signed_exp(1, _logcosh(coordinate) - log_denominator, "affine flow scale")
        shift = (0.0 if delta == 0 else
                 _signed_exp(delta, _logsinh_abs(delta) - log_denominator, "affine flow shift"))
        return scale, shift


@dataclass(frozen=True)
class AffineSharedPath:
    """Minimum energy for one prescribed SHARED map q -> scale*q+shift.

    A positive scale is necessary. The control is a constant-speed upper-half-
    plane geodesic. Stable nonnegative log-ratio sums avoid the v1 subtraction.
    Exact rational arithmetic only forms the offset from finite input floats;
    the path, control, and energy remain a binary64 numerical reference.
    """

    scale: float
    shift: float
    horizon: float
    distance: float
    theta0: float

    @classmethod
    def from_flow(cls, scale, shift, horizon=1.0):
        scale = _input_float(scale, "final scale")
        shift = _input_float(shift, "final shift")
        horizon = _horizon(horizon)
        if scale <= 0:
            raise UnreachableEndpoints("a scalar affine flow has a positive scale")
        return cls(scale, shift, horizon, _shared_distance(scale, shift),
                   _shared_theta0(scale, shift))

    @property
    def energy(self):
        return _energy((self.distance,), self.horizon)

    def _log_scale(self, fraction):
        if fraction == 0:
            return 0.0
        if fraction == 1:
            return math.log(self.scale)
        if self.shift == 0:
            return fraction * math.log(self.scale)
        return _logadd(_log_sinh_fraction(1 - fraction, self.distance),
                       math.log(self.scale) + _log_sinh_fraction(fraction, self.distance))

    def _theta(self, fraction):
        return self.theta0 + fraction * self.distance

    def flow(self, time):
        time = _time(time, self.horizon)
        if time == 0 or self.distance == 0:
            return 1.0, 0.0
        if time == self.horizon:
            return self.scale, self.shift
        fraction = time / self.horizon
        scale = _signed_exp(1, self._log_scale(fraction), "shared flow scale")
        if self.shift == 0:
            return scale, 0.0
        log_ratio = _log_sinh_fraction(fraction, self.distance)
        shift = _signed_exp(self.shift, math.log(abs(self.shift)) + log_ratio,
                            "shared flow shift")
        return scale, shift

    def flow_derivative(self, time):
        fraction = _time(time, self.horizon) / self.horizon
        if self.distance == 0:
            return 0.0, 0.0
        if self.shift == 0:
            scale = _signed_exp(1, self._log_scale(fraction), "shared flow scale")
            return (_muldiv((math.log(self.scale), scale), (self.horizon,),
                            "shared flow scale derivative"), 0.0)
        tangent = math.tanh(self._theta(fraction))
        scale_derivative = (0.0 if tangent == 0 else
                            _signed_exp(tangent,
                                        math.log(self.distance) - math.log(self.horizon)
                                        + math.log(abs(tangent)) + self._log_scale(fraction),
                                        "shared flow scale derivative"))
        shift_derivative = _signed_exp(
            self.shift,
            math.log(abs(self.shift)) - math.log(self.horizon)
            + _logcosh(fraction * self.distance) - _log_sinhc(self.distance),
            "shared flow shift derivative",
        )
        return scale_derivative, shift_derivative

    def control(self, time):
        fraction = _time(time, self.horizon) / self.horizon
        if self.distance == 0:
            return 0.0, 0.0
        if self.shift == 0:
            return (_muldiv((math.log(self.scale),), (self.horizon,),
                            "shared scale control"), 0.0)
        theta = self._theta(fraction)
        scale_control = _muldiv((self.distance, math.tanh(theta)), (self.horizon,),
                               "shared scale control")
        shift_control = _signed_exp(
            self.shift, math.log(self.distance) - math.log(self.horizon) - _logcosh(theta),
            "shared translation control",
        )
        return scale_control, shift_control
