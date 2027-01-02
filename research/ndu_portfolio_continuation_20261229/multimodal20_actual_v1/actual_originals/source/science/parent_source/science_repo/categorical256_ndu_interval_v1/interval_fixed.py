"""Directed fixed-grid intervals; every endpoint is an integer divided by 2**256."""
from dataclasses import dataclass
from math import isqrt

BITS = 256
SCALE = 1 << BITS
WORK = {"integer_square_root_calls": 0}

def integer(value):
    if type(value) is not int or value.bit_length() > 4096:
        raise ValueError("bounded exact integer required")
    return value

def ceildiv(a, b):
    if b <= 0:
        raise ValueError("positive divisor required")
    return -((-a) // b)

@dataclass(frozen=True)
class Interval:
    lo: int
    hi: int

    def __post_init__(self):
        integer(self.lo)
        integer(self.hi)
        if self.lo > self.hi:
            raise ValueError("ordered interval required")

    def record(self):
        return {"lo_units": str(self.lo), "hi_units": str(self.hi),
                "denominator_bits": BITS, "width_units": str(self.hi - self.lo)}

def point(units):
    return Interval(integer(units), units)

def rational(numerator, denominator=1):
    integer(numerator)
    integer(denominator)
    if denominator <= 0:
        raise ValueError("positive rational denominator required")
    n = numerator * SCALE
    return Interval(n // denominator, ceildiv(n, denominator))

ZERO = point(0)
ONE = point(SCALE)

def add(a, b):
    return Interval(a.lo + b.lo, a.hi + b.hi)

def neg(a):
    return Interval(-a.hi, -a.lo)

def sub(a, b):
    return add(a, neg(b))

def mul(a, b):
    products = (a.lo * b.lo, a.lo * b.hi, a.hi * b.lo, a.hi * b.hi)
    return Interval(min(products) // SCALE, ceildiv(max(products), SCALE))

def scale(a, n):
    integer(n)
    values = (a.lo * n, a.hi * n)
    return Interval(min(values), max(values))

def divide_integer(a, n):
    integer(n)
    if n <= 0:
        raise ValueError("positive divisor required")
    return Interval(a.lo // n, ceildiv(a.hi, n))

def div(a, b):
    if b.lo <= 0:
        raise ValueError("strictly positive denominator interval required")
    corners = [(x * SCALE, y) for x in (a.lo, a.hi) for y in (b.lo, b.hi)]
    return Interval(min(n // d for n, d in corners),
                    max(ceildiv(n, d) for n, d in corners))

def square(a):
    upper = max(a.lo * a.lo, a.hi * a.hi)
    lower = 0 if a.lo <= 0 <= a.hi else min(a.lo * a.lo, a.hi * a.hi)
    return Interval(lower // SCALE, ceildiv(upper, SCALE))

def sqrt_bounds(a):
    if a.lo < 0:
        raise ValueError("nonnegative radicand required")
    lo = isqrt(a.lo * SCALE)
    hi = isqrt(a.hi * SCALE)
    WORK["integer_square_root_calls"] += 2
    if hi * hi != a.hi * SCALE:
        hi += 1
    return Interval(lo, hi)

def intersect(a, b):
    return Interval(max(a.lo, b.lo), min(a.hi, b.hi))

def recorded_binary64(word):
    """Interpret the recorded word exactly, then enclose it on the fixed grid."""
    if (type(word) is not str or len(word) != 16
            or any(c not in "0123456789abcdef" for c in word)):
        raise ValueError("sixteen lowercase hexadecimal digits required")
    raw = int(word, 16)
    exponent, fraction = (raw >> 52) & 2047, raw & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("finite recorded binary64 required")
    sign = -1 if raw >> 63 else 1
    if exponent == 0:
        numerator, power = sign * fraction, -1074
    else:
        numerator, power = sign * ((1 << 52) + fraction), exponent - 1075
    if power >= 0:
        return rational(numerator << power)
    return rational(numerator, 1 << (-power))

# The production objective uses these recorded IEEE-754 words as exact constants.
PROFILE_WORDS = {
    "delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4022000000000000", "rate": "3fa0000000000000",
}
DELTA = recorded_binary64(PROFILE_WORDS["delta"])
RHO = recorded_binary64(PROFILE_WORDS["rho"])
LAMBDA = recorded_binary64(PROFILE_WORDS["lambda"])
BETA = recorded_binary64(PROFILE_WORDS["beta"])
M = recorded_binary64(PROFILE_WORDS["M"])
RATE = recorded_binary64(PROFILE_WORDS["rate"])
if (DELTA != ONE or M != rational(9) or RATE != rational(1, 32)
        or any(x.lo != x.hi for x in (RHO, LAMBDA, BETA))):
    raise ValueError("exact frozen profile must lie on the fixed grid")
