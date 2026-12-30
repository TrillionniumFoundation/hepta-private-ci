"""Rational outward enclosures for a small, explicitly bounded HCSN audit.

This module never calls a floating-point exponential or square root. The
dyadic grid controls representation size; every rounding is outward. It is
a research checker, not a replacement for the HIA runtime or a task learner.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import factorial, isqrt

BITS = 128
GRID = 1 << BITS
EXP_TERMS = 32
PHI_TERMS = 32


def require(condition, message):
    if not condition:
        raise ValueError(message)


def lower(value):
    value = F(value)
    return F((value.numerator * GRID) // value.denominator, GRID)


def upper(value):
    value = F(value)
    return F(-((-value.numerator * GRID) // value.denominator), GRID)


@dataclass(frozen=True)
class Interval:
    lo: F
    hi: F

    def __post_init__(self):
        object.__setattr__(self, "lo", F(self.lo))
        object.__setattr__(self, "hi", F(self.hi))
        require(self.lo <= self.hi, "reversed interval")

    @staticmethod
    def point(value):
        return Interval(F(value), F(value))

    @staticmethod
    def enclose(lo, hi):
        return Interval(lower(lo), upper(hi))

    def __add__(self, other):
        other = interval(other)
        return Interval.enclose(self.lo + other.lo, self.hi + other.hi)

    __radd__ = __add__

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + -interval(other)

    def __rsub__(self, other):
        return interval(other) + -self

    def __mul__(self, other):
        other = interval(other)
        ends = [a * b for a in (self.lo, self.hi)
                for b in (other.lo, other.hi)]
        return Interval.enclose(min(ends), max(ends))

    __rmul__ = __mul__

    def reciprocal(self):
        require(not self.lo <= 0 <= self.hi, "division interval contains zero")
        return Interval.enclose(1 / self.hi, 1 / self.lo)

    def __truediv__(self, other):
        return self * interval(other).reciprocal()

    def __rtruediv__(self, other):
        return interval(other) * self.reciprocal()

    def square(self):
        low = F(0) if self.lo <= 0 <= self.hi else min(self.lo**2, self.hi**2)
        return Interval.enclose(low, max(self.lo**2, self.hi**2))

    def sqrt(self):
        require(self.lo >= 0, "square-root interval contains negative values")
        return Interval(sqrt_bounds(self.lo)[0], sqrt_bounds(self.hi)[1])

    def clamp(self, low, high):
        low, high = F(low), F(high)
        require(low <= high, "reversed clamp bounds")
        return Interval(max(low, min(high, self.lo)), max(low, min(high, self.hi)))

    def intersect(self, low, high):
        # Only use where an independently proved invariant supplies this range.
        return Interval(max(F(low), self.lo), min(F(high), self.hi))

    def absolute_upper(self):
        return max(abs(self.lo), abs(self.hi))


def interval(value):
    return value if isinstance(value, Interval) else Interval.point(value)


def sqrt_bounds(value):
    value = F(value)
    require(value >= 0, "negative square-root argument")
    integer = isqrt((value.numerator * GRID * GRID) // value.denominator)
    lo = F(integer, GRID)
    hi = lo if lo * lo == value else F(integer + 1, GRID)
    require(lo * lo <= value <= hi * hi, "directed square-root check")
    return lo, hi


@lru_cache(maxsize=8192)
def exp_point(value):
    value = F(value)
    require(abs(value) <= 64, "exponential argument outside audit domain [-64,64]")
    small, squarings = abs(value), 0
    while small > F(1, 8):
        small /= 2
        squarings += 1
    term = total = F(1)
    for degree in range(1, EXP_TERMS + 1):
        term *= small / degree
        total += term
    first_omitted = term * small / (EXP_TERMS + 1)
    # Every subsequent term ratio is <= small/(N+2), hence a geometric tail.
    remainder = first_omitted / (1 - small / (EXP_TERMS + 2))
    result = Interval.enclose(total, total + remainder)
    if value < 0:
        result = result.reciprocal()
    for _ in range(squarings):
        result = result.square()
    return result


def exp(value):
    value = interval(value)
    return Interval(exp_point(value.lo).lo, exp_point(value.hi).hi)


def sigmoid(value):
    return 1 / (1 + exp(-interval(value)))


def phi(value):
    """Integral of exp(-t*g), t in [0,1], including a gap crossing zero."""
    value = interval(value)
    amplitude = value.absolute_upper()
    require(amplitude <= 1, "phi argument outside audit domain [-1,1]")
    term = total = Interval.point(1)
    for degree in range(1, PHI_TERMS + 1):
        term = term * (-value) / (degree + 1)
        total = total + term
    # Taylor's integral remainder: exp(|g|)|g|^(N+1)/(N+2)!, and e < 3.
    remainder = 3 * amplitude**(PHI_TERMS + 1) / factorial(PHI_TERMS + 2)
    return total + Interval(-remainder, remainder)


def norm_upper(values):
    bounds = [interval(value).absolute_upper() for value in values]
    return sqrt_bounds(sum((value * value for value in bounds), F(0)))[1]


def norm_lower_points(values):
    return sqrt_bounds(sum((F(value)**2 for value in values), F(0)))[0]


def error_upper(actual, ideal):
    actual, ideal = F(actual), interval(ideal)
    return max(abs(actual - ideal.lo), abs(actual - ideal.hi))


def linear(matrix, bias, values):
    require(len(matrix) == len(bias), "linear row/bias shape mismatch")
    result = []
    for row, intercept in zip(matrix, bias):
        require(len(row) == len(values), "linear input shape mismatch")
        result.append(sum((F(weight) * interval(value)
                           for weight, value in zip(row, values)), interval(intercept)))
    return result


def normalize(values, epsilon):
    require(len(values) > 0 and F(epsilon) > 0, "invalid RMS domain")
    denominator = (sum((interval(value).square() for value in values),
                       Interval.point(0)) / len(values) + F(epsilon)).sqrt()
    return [interval(value) / denominator for value in values]


def channels(drive_pre, constants):
    x = interval(constants["bias"]) - interval(drive_pre)
    y = Interval(max(F(0), x.lo), max(F(0), x.hi))
    z = exp(-y)
    gap = 1 - z
    a, u, w = (F(constants[key]) for key in ("a", "u", "w"))
    call = gap.square() * (a * (2 + z) + u * (3 + 2 * z + z.square()))
    call = call + w * (y * z.square().square() - gap)
    put = (1 + 3 * y) * exp(-3 * y)
    if x.lo >= 0:
        hit = (F(5, 8) + y / 2) * z.square()
    elif x.hi <= 0:
        hit = 1 - F(3, 8) * exp(2 * x)
    else:
        # Both pieces agree at zero. Enclose both restricted domains.
        yp = Interval(0, x.hi)
        positive = (F(5, 8) + yp / 2) * exp(-2 * yp)
        negative = 1 - F(3, 8) * exp(2 * Interval(x.lo, 0))
        hit = Interval(min(positive.lo, negative.lo), max(positive.hi, negative.hi))
    return call.clamp(0, 1), put.clamp(0, 1), hit.clamp(0, 1)


def ideal_coefficients(drive_pre, time_pre, config, constants):
    require(0 < F(config["dt_min"]) <= F(config["dt_max"]) <= 1,
            "coefficient audit requires 0 < dt_min <= dt_max <= 1")
    for key, cap in (("a", F(1, 5)), ("u", F(27, 100)), ("w", F(9, 50))):
        require(0 <= F(constants[key]) <= cap, "channel constant outside proved cap")
    duration = F(config["dt_min"]) + (F(config["dt_max"]) - F(config["dt_min"])) * sigmoid(time_pre)
    call, put, hit = channels(drive_pre, constants)
    rate = F(1, 2) + hit
    equilibrium = F(1, 2) / rate
    steady = (3 * call + 9 * put + 4 * equilibrium * hit) / 16
    db, da = exp(-F(3, 4) * duration), exp(-rate * duration)
    gap = (rate - F(3, 4)) * duration
    integral = duration * db * phi(gap)
    coupling = F(3, 16) * hit * integral
    rb = (1 - db) * steady - coupling * equilibrium
    ra = (1 - da) * equilibrium
    # These individual ranges follow from the ideal unit-square invariant.
    return {key: value.intersect(0, 1) for key, value in
            dict(db=db, g=coupling, rb=rb, da=da, ra=ra).items()}


def local_rms_upper(actual_hidden, input_error_upper, epsilon):
    require(len(actual_hidden) > 0 and F(epsilon) > 0, "invalid local RMS domain")
    require(F(input_error_upper) >= 0, "negative input error bound")
    norm_low = norm_lower_points(actual_hidden)
    minimum = max(F(0), norm_low - F(input_error_upper))
    denominator_squared = minimum**2 / len(actual_hidden) + F(epsilon)
    require(denominator_squared > 0, "nonpositive RMS denominator bound")
    result = Interval.point(denominator_squared).sqrt().reciprocal().hi
    require(result**2 * denominator_squared >= 1, "RMS inverse upper check")
    return result, norm_low, minimum
