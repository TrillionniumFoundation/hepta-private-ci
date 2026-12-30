"""Pure integer/rational primitives; no files, models or float arithmetic."""
from fractions import Fraction
from math import isqrt


QUANTIZATION_BITS = 48
SQRT_BITS = 128


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    require(type(value) in (int, Fraction), "exact int or Fraction required")
    return Fraction(value)


def interval(value):
    require(type(value) in (tuple, list) and len(value) == 2, "two exact endpoints")
    lo, hi = map(rational, value)
    require(lo <= hi, "ordered interval")
    return lo, hi


def round_even_ratio(numerator, denominator):
    require(type(numerator) is int and type(denominator) is int and denominator > 0,
            "integer ratio with positive denominator")
    q, rem = divmod(numerator, denominator)
    twice = 2 * rem
    return q + int(twice > denominator or (twice == denominator and q % 2 != 0))


def binary64_ratio(bits):
    require(type(bits) is int and 0 <= bits < 1 << 64, "raw binary64 word")
    exponent, significand = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    require(exponent != 2047, "nonfinite binary64 rejected")
    power = -1074 if exponent == 0 else exponent - 1075
    if exponent:
        significand += 1 << 52
    if bits >> 63:
        significand = -significand
    if power >= 0:
        return significand << power, 1
    return significand, 1 << (-power)


def exact_binary64(bits):
    return Fraction(*binary64_ratio(bits))


def quantize_binary64(bits, strict_limit):
    limit = rational(strict_limit)
    require(limit > 0, "positive predeclared input domain")
    numerator, denominator = binary64_ratio(bits)
    require(abs(numerator) * limit.denominator <= limit.numerator * denominator,
            "valid captured z outside exact A64")
    scale = 1 << QUANTIZATION_BITS
    q = round_even_ratio(numerator * scale, denominator)
    require(2 * abs(q * denominator - numerator * scale) <= denominator,
            "nearest-even half-step error bound")
    require(abs(q) * 20 <= 7 * scale, "Q48 value outside fixed polynomial domain")
    return q


def sqrt_interval(value):
    x = rational(value)
    require(x >= 0, "nonnegative square root")
    scaled = x.numerator << (2 * SQRT_BITS)
    lower = isqrt(scaled // x.denominator)
    lower_square = lower * lower * x.denominator
    require(lower_square <= scaled < (lower + 1) ** 2 * x.denominator,
            "integer sqrt floor enclosure")
    upper = lower if lower_square == scaled else lower + 1
    require(upper * upper * x.denominator >= scaled, "sqrt upper enclosure")
    scale = 1 << SQRT_BITS
    return Fraction(lower, scale), Fraction(upper, scale)


def interval_add(left, right):
    a, b = interval(left)
    c, d = interval(right)
    return a + c, b + d


def interval_sub(left, right):
    a, b = interval(left)
    c, d = interval(right)
    return a - d, b - c


def interval_scale(value, scalar):
    lo, hi = interval(value)
    s = rational(scalar)
    return (lo * s, hi * s) if s >= 0 else (hi * s, lo * s)


def divide_by_positive_interval(numerator, denominator):
    n = rational(numerator)
    lo, hi = interval(denominator)
    require(lo > 0, "strictly positive denominator interval")
    return (n / hi, n / lo) if n >= 0 else (n / lo, n / hi)


def expand(value, error):
    lo, hi = interval(value)
    e = rational(error)
    require(e >= 0, "nonnegative outward error")
    return lo - e, hi + e


def outward_q128(value):
    lo, hi = interval(value)
    scale = 1 << SQRT_BITS
    lower = (lo.numerator * scale) // lo.denominator
    upper = -((-hi.numerator * scale) // hi.denominator)
    result = Fraction(lower, scale), Fraction(upper, scale)
    require(result[0] <= lo <= hi <= result[1], "outward Q128 endpoints")
    return result


def rational_record(value):
    x = rational(value)
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def interval_record(value):
    lo, hi = interval(value)
    return {"lower": rational_record(lo), "upper": rational_record(hi)}
