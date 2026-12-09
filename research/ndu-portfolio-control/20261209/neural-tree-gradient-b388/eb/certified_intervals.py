"""Outward dyadic intervals with explicit rational exp and log remainders."""

from fractions import Fraction as F
from functools import lru_cache
import math


BITS = 192
SCALE = 1 << BITS
EXP_TERMS = 64
LOG_TERMS = 80


def down(x):
    value = F(x) * SCALE
    return F(value.numerator // value.denominator, SCALE)


def up(x):
    value = F(x) * SCALE
    return F(-((-value.numerator) // value.denominator), SCALE)


class Interval:
    def __init__(self, lo, hi=None):
        self.lo = down(lo)
        self.hi = up(lo if hi is None else hi)
        assert self.lo <= self.hi

    def __add__(self, other):
        other = as_interval(other)
        return Interval(self.lo + other.lo, self.hi + other.hi)

    __radd__ = __add__

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + -as_interval(other)

    def __rsub__(self, other):
        return as_interval(other) + -self

    def __mul__(self, other):
        other = as_interval(other)
        products = (
            self.lo * other.lo,
            self.lo * other.hi,
            self.hi * other.lo,
            self.hi * other.hi,
        )
        return Interval(min(products), max(products))

    __rmul__ = __mul__

    def reciprocal(self):
        assert not self.lo <= 0 <= self.hi
        values = (1 / self.lo, 1 / self.hi)
        return Interval(min(values), max(values))

    def __truediv__(self, other):
        return self * as_interval(other).reciprocal()

    def __rtruediv__(self, other):
        return as_interval(other) * self.reciprocal()

    def contains(self, value):
        return self.lo <= F(value) <= self.hi

    def record(self):
        return {
            "lower": str(self.lo),
            "upper": str(self.hi),
            "width": str(self.hi - self.lo),
            "lower_float_diagnostic": float(self.lo),
            "upper_float_diagnostic": float(self.hi),
        }


def as_interval(value):
    return value if isinstance(value, Interval) else Interval(value)


def exp_scalar(x):
    x = F(x)
    if x < 0:
        return exp_scalar(-x).reciprocal()
    reduced, squarings = x, 0
    while reduced > F(1, 2):
        reduced /= 2
        squarings += 1
    total = term = Interval(1)
    for n in range(1, EXP_TERMS + 1):
        term = term * reduced / n
        total = total + term
    first_omitted = reduced ** (EXP_TERMS + 1) / math.factorial(EXP_TERMS + 1)
    remainder = first_omitted / (1 - reduced / (EXP_TERMS + 2))
    total = total + Interval(0, remainder)
    for _ in range(squarings):
        total = total * total
    return total


def exp_interval(value):
    value = as_interval(value)
    return Interval(exp_scalar(value.lo).lo, exp_scalar(value.hi).hi)


def log_unit_scalar(x):
    x = F(x)
    assert 1 <= x <= 2
    z = (x - 1) / (x + 1)
    term = Interval(z)
    square = Interval(z) * z
    total = Interval(0)
    for n in range(LOG_TERMS):
        total = total + term / (2 * n + 1)
        term = term * square
    remainder = 2 * z ** (2 * LOG_TERMS + 1) / ((2 * LOG_TERMS + 1) * (1 - z * z))
    return 2 * total + Interval(0, remainder)


@lru_cache(maxsize=1)
def log_two():
    return log_unit_scalar(F(2))


def log_scalar(x):
    x = F(x)
    assert x > 0
    exponent = 0
    while x < 1:
        x *= 2
        exponent -= 1
    while x >= 2:
        x /= 2
        exponent += 1
    return log_unit_scalar(x) + exponent * log_two()


def log_interval(value):
    value = as_interval(value)
    assert value.lo > 0
    return Interval(log_scalar(value.lo).lo, log_scalar(value.hi).hi)
