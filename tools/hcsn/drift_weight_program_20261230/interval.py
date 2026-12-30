"""Exact-rational outward intervals for the fixed drift-weight experiment.

Every stored interval endpoint is a multiple of 2**-192.  Arithmetic is
performed with Fraction before outward rounding.  There is no float,
quadrature, special-function library, global numerical cache, or numerical
evaluation at import time.  The special-function inputs are exact rational
numbers, not rounded square roots subsequently squared again.

The counter scope is the four explicit pi/sqrt/exp/erfc entries and their
actual series/root/squaring work.  Ordinary Interval arithmetic is not
claimed to be individually counted.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt


PRECISION_BITS = 192
SCALE = 1 << PRECISION_BITS
MACHIN_TERMS = 96
EXP_LOWER_TERMS = 64
EXP_UPPER_TERMS = 65
ERFC_TERMS = 384
MAX_EXP_ARGUMENT = Fraction(64)
MAX_ERFC_SQUARE = Fraction(64)

ARITHMETIC_PROFILE = {
    "precision_bits": PRECISION_BITS,
    "machin_terms_per_arctangent": MACHIN_TERMS,
    "exp_lower_terms": EXP_LOWER_TERMS,
    "exp_upper_terms": EXP_UPPER_TERMS,
    "erfc_terms": ERFC_TERMS,
    "max_abs_exp_argument": MAX_EXP_ARGUMENT,
    "max_erfc_square": MAX_ERFC_SQUARE,
    "rounding": "outward dyadic after construction and each interval operation",
    "erfc_argument": "exact sign and exact rational square",
}


def _require_fraction(value, name):
    if type(value) is not Fraction:
        raise TypeError(name + " must be an exact Fraction")
    return value


def _down(value):
    return Fraction((value.numerator * SCALE) // value.denominator, SCALE)


def _up(value):
    return -_down(-value)


def _bounds(value):
    if isinstance(value, Interval):
        return value.lo, value.hi
    if type(value) is Fraction:
        return value, value
    if type(value) is int:
        exact = Fraction(value)
        return exact, exact
    raise TypeError("interval arithmetic accepts Interval, Fraction, or non-bool int")


@dataclass(frozen=True, slots=True)
class Interval:
    lo: Fraction
    hi: Fraction

    def __post_init__(self):
        _require_fraction(self.lo, "lo")
        _require_fraction(self.hi, "hi")
        if self.lo > self.hi:
            raise ValueError("interval lower endpoint exceeds upper endpoint")
        object.__setattr__(self, "lo", _down(self.lo))
        object.__setattr__(self, "hi", _up(self.hi))

    def __add__(self, other):
        lo, hi = _bounds(other)
        return Interval(self.lo + lo, self.hi + hi)

    def __radd__(self, other):
        return self + other

    def __sub__(self, other):
        lo, hi = _bounds(other)
        return Interval(self.lo - hi, self.hi - lo)

    def __rsub__(self, other):
        lo, hi = _bounds(other)
        return Interval(lo - self.hi, hi - self.lo)

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __mul__(self, other):
        lo, hi = _bounds(other)
        products = (self.lo * lo, self.lo * hi, self.hi * lo, self.hi * hi)
        return Interval(min(products), max(products))

    def __rmul__(self, other):
        return self * other

    def __truediv__(self, other):
        lo, hi = _bounds(other)
        if lo <= 0 <= hi:
            raise ZeroDivisionError("divisor interval contains zero")
        quotients = (self.lo / lo, self.lo / hi, self.hi / lo, self.hi / hi)
        return Interval(min(quotients), max(quotients))

    def __rtruediv__(self, other):
        lo, hi = _bounds(other)
        if self.lo <= 0 <= self.hi:
            raise ZeroDivisionError("divisor interval contains zero")
        quotients = (lo / self.lo, lo / self.hi, hi / self.lo, hi / self.hi)
        return Interval(min(quotients), max(quotients))

    def square(self):
        upper = max(self.lo * self.lo, self.hi * self.hi)
        lower = Fraction(0) if self.lo <= 0 <= self.hi else min(self.lo * self.lo, self.hi * self.hi)
        return Interval(lower, upper)

    @property
    def midpoint(self):
        return (self.lo + self.hi) / 2

    @property
    def width(self):
        return self.hi - self.lo

    @property
    def max_abs(self):
        return max(abs(self.lo), abs(self.hi))

    def to_record(self):
        return {"lo": str(self.lo), "hi": str(self.hi), "precision_bits": PRECISION_BITS}


def point(value):
    """Enclose an exact rational, which need not lie on the Q192 lattice."""
    _require_fraction(value, "value")
    return Interval(value, value)


def new_counters():
    result = {name + suffix: 0 for name in ("pi", "sqrt", "exp", "erfc")
              for suffix in ("_attempts", "_completed")}
    result.update(atan_series_terms=0, atan_next_terms=0,
                  sqrt_isqrt_calls=0, exp_series_terms=0,
                  exp_halvings=0, exp_squarings=0,
                  erfc_series_terms=0, erfc_next_terms=0)
    return result


def _count(counters, name, amount=1):
    if counters is not None:
        counters[name] = counters.get(name, 0) + amount


def _atan_reciprocal_bounds(denominator, counters):
    # With 96 terms the last term is negative.  The remaining tail starts
    # positive and decreases, giving [sum_96, sum_96 + next_positive_term].
    x = Fraction(1, denominator)
    power = x
    total = Fraction(0)
    for n in range(MACHIN_TERMS):
        term = power / (2 * n + 1)
        total += term if n % 2 == 0 else -term
        _count(counters, "atan_series_terms")
        power *= x * x
    next_term = power / (2 * MACHIN_TERMS + 1)
    _count(counters, "atan_next_terms")
    return total, total + next_term


def pi(*, counters=None):
    """Machin identity with exact finite sums and alternating remainders."""
    _count(counters, "pi_attempts")
    low5, high5 = _atan_reciprocal_bounds(5, counters)
    low239, high239 = _atan_reciprocal_bounds(239, counters)
    result = Interval(16 * low5 - 4 * high239, 16 * high5 - 4 * low239)
    _count(counters, "pi_completed")
    return result


def _sqrt_fraction_bounds(value, counters):
    # floor(sqrt(floor(x))) == floor(sqrt(x)) for x >= 0.
    scaled_floor = (value.numerator * SCALE * SCALE) // value.denominator
    k = isqrt(scaled_floor)
    _count(counters, "sqrt_isqrt_calls")
    lower = Fraction(k, SCALE)
    upper = lower if lower * lower == value else Fraction(k + 1, SCALE)
    return lower, upper


def sqrt(value, *, counters=None):
    """Monotone outward square root, including exact zero endpoints."""
    _count(counters, "sqrt_attempts")
    if type(value) is Fraction:
        lo = hi = value
    elif isinstance(value, Interval):
        lo, hi = value.lo, value.hi
    else:
        raise TypeError("sqrt input must be Fraction or Interval")
    if lo < 0:
        raise ValueError("sqrt input interval must be nonnegative")
    lower, upper_at_lo = _sqrt_fraction_bounds(lo, counters)
    upper = upper_at_lo if hi == lo else _sqrt_fraction_bounds(hi, counters)[1]
    result = Interval(lower, upper)
    _count(counters, "sqrt_completed")
    return result


def exp(value, *, counters=None):
    """Enclose exp(x) for exact rational |x| <= 64.

    Scale |x| to t <= 1/8.  The 64-term and 65-term alternating sums bound
    exp(-t).  For x>0 invert this well-conditioned base before squaring;
    inverting a tiny final exp(-x) enclosure would needlessly widen it.
    Every subsequent multiplication and reciprocal is rounded outward.
    """
    _count(counters, "exp_attempts")
    _require_fraction(value, "exp input")
    if abs(value) > MAX_EXP_ARGUMENT:
        raise ValueError("exp input is outside [-64,64]")
    if value == 0:
        result = point(Fraction(1))
        _count(counters, "exp_completed")
        return result
    t = abs(value)
    halvings = 0
    while t > Fraction(1, 8):
        t /= 2
        halvings += 1
        _count(counters, "exp_halvings")
    term = total = Fraction(1)
    lower = None
    _count(counters, "exp_series_terms")
    for n in range(1, EXP_UPPER_TERMS):
        term *= -t / n
        total += term
        _count(counters, "exp_series_terms")
        if n + 1 == EXP_LOWER_TERMS:
            lower = total
    if lower is None:
        raise RuntimeError("frozen exp lower sum was not recorded")
    result = Interval(lower, total)
    if value > 0:
        result = Fraction(1) / result
    for _ in range(halvings):
        result = result.square()
        _count(counters, "exp_squarings")
    _count(counters, "exp_completed")
    return result


def erfc_signed_square(sign, q, *, counters=None):
    """Enclose erfc(sign*sqrt(q)) from an exact rational square q in [0,64].

    The polynomial sum is accumulated as exact Fraction, not as an interval
    at each alternating term.  Its 384th omitted term is positive.  For
    every later term, the absolute ratio is <=64/(n+1)<1.  Thus the entire
    omitted alternating tail is between zero and that next term, even
    though some early retained terms can grow before they decrease.
    """
    _count(counters, "erfc_attempts")
    if type(sign) is not int:
        raise TypeError("erfc sign must be a non-bool integer")
    if sign not in (-1, 0, 1):
        raise ValueError("erfc sign must be -1, 0, or 1")
    _require_fraction(q, "erfc squared argument")
    if q < 0 or q > MAX_ERFC_SQUARE:
        raise ValueError("erfc squared argument is outside [0,64]")
    if sign == 0 and q != 0:
        raise ValueError("zero erfc sign requires zero squared argument")
    if q == 0:
        result = point(Fraction(1))
        _count(counters, "erfc_completed")
        return result
    term = total = Fraction(1)
    _count(counters, "erfc_series_terms")
    for n in range(1, ERFC_TERMS):
        term *= -q * Fraction(2 * n - 1, n * (2 * n + 1))
        total += term
        _count(counters, "erfc_series_terms")
    n = ERFC_TERMS
    next_term = term * -q * Fraction(2 * n - 1, n * (2 * n + 1))
    _count(counters, "erfc_next_terms")
    series = Interval(total, total + next_term)
    root_q = sqrt(q, counters=counters)
    root_pi = sqrt(pi(counters=counters), counters=counters)
    result = Fraction(1) - sign * (Fraction(2) * root_q / root_pi) * series
    _count(counters, "erfc_completed")
    return result
