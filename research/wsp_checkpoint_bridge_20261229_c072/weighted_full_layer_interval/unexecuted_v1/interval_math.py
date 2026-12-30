"""Integer outward intervals for one frozen real PRICE reachability bound.

Endpoints have denominator 2**128. No floating-point value decides a bound.
IEEE input values have exact denominator 2**149; affine products use 2**298.
"""
from fractions import Fraction
import math
import struct

P = 128
S = 1 << P
Q = 149
TAYLOR_DEGREE = 128
TAIL_CUTOFF = 8
L1 = Fraction(113, 100)
L2 = Fraction(4, 5)
TAIL_ERROR = Fraction(1, 2 * 7**16)


def need(condition, name):
    if not condition:
        raise ValueError(name)


def ceiling(n, d):
    need(d > 0, "POSITIVE_DENOMINATOR")
    return -((-n) // d)


def rational(n, d=1):
    need(d > 0, "POSITIVE_RATIONAL_DENOMINATOR")
    return n * S // d, ceiling(n * S, d)


def dyadic(n, shift):
    return rational(n, 1 << shift)


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def subtract(a, b):
    return a[0] - b[1], a[1] - b[0]


def multiply(a, b):
    terms = (a[0]*b[0], a[0]*b[1], a[1]*b[0], a[1]*b[1])
    return min(terms) // S, ceiling(max(terms), S)


def scale(a, n, d=1):
    need(d > 0, "POSITIVE_SCALE_DENOMINATOR")
    ends = a[0]*n, a[1]*n
    return min(ends) // d, ceiling(max(ends), d)


def minimum(a, b):
    return min(a[0], b[0]), min(a[1], b[1])


def sqrt_rational(n, d):
    need(n >= 0 and d > 0, "SQRT_DOMAIN")
    numerator = n * S * S
    lo = math.isqrt(numerator // d)
    exact = lo*lo*d == numerator
    hi = lo if exact else lo+1
    need(lo*lo*d <= numerator <= hi*hi*d, "SQRT_OUTWARD_SQUARE_CHECK")
    need(exact or numerator < hi*hi*d, "SQRT_STRICT_UPPER_CHECK")
    return lo, hi


def norm(values, shift):
    return sqrt_rational(sum(v*v for v in values), 1 << (2*shift))


def interval_norm(values):
    upper_squared = sum(max(abs(lo), abs(hi))**2 for lo, hi in values)
    return 0, sqrt_rational(upper_squared, S*S)[1]


def atan_reciprocal_bounds(q, terms):
    total = sum((Fraction((-1)**k, (2*k+1)*q**(2*k+1))
                 for k in range(terms)), Fraction(0))
    following = Fraction((-1)**terms, (2*terms+1)*q**(2*terms+1))
    return min(total, total+following), max(total, total+following)


def constants():
    a, b = atan_reciprocal_bounds(5, 40), atan_reciprocal_bounds(239, 12)
    pi_lo, pi_hi = 16*a[0]-4*b[1], 16*a[1]-4*b[0]
    need(Fraction(314, 100) < pi_lo < pi_hi < Fraction(22, 7), "MACHIN_PI_BRACKET")
    c_low_sq, c_high_sq = 1/(2*pi_hi), 1/(2*pi_lo)
    c = (sqrt_rational(c_low_sq.numerator, c_low_sq.denominator)[0],
         sqrt_rational(c_high_sq.numerator, c_high_sq.denominator)[1])
    integral_upper = sum((Fraction((-1)**k, math.factorial(k)*(2*k+1))
                          for k in range(7)), Fraction(0))
    exp_upper = sum((Fraction((-1)**k, math.factorial(k))
                    for k in range(9)), Fraction(0))
    sqrt_pi_lower = Fraction(443, 250)
    need(sqrt_pi_lower**2 < pi_lo, "SQRT_PI_LOWER")
    gprime_upper = Fraction(1, 2)+(integral_upper+exp_upper)/sqrt_pi_lower
    need(1 < gprime_upper < L1, "GELU_GLOBAL_L1_113_OVER_100")
    need(2/pi_lo < L2*L2, "GELU_GLOBAL_L2_4_OVER_5")
    need(sum((Fraction(2**k, math.factorial(k)) for k in range(5)), Fraction(0)) == 7,
         "EXP2_STRICT_POSITIVE_TAIL_PROOF")
    return {"pi": (pi_lo, pi_hi), "c": c, "gprime_upper": gprime_upper,
            "integral_upper": integral_upper, "exp_upper": exp_upper}


def gelu(n, shift, c):
    """Enclose exact GELU(n/2**shift), without a monotonicity assumption."""
    if n == 0:
        return 0, 0
    positive = n > 0
    magnitude = abs(n)
    t = dyadic(magnitude, shift)
    if magnitude >= TAIL_CUTOFF << shift:
        error = rational(TAIL_ERROR.numerator, TAIL_ERROR.denominator)[1]
        return (t[0]-error, t[1]) if positive else (-error, 0)
    square = multiply(t, t)
    term = t
    polynomial = t
    for k in range(1, TAYLOR_DEGREE+1):
        term = scale(multiply(term, square), 2*k-1, 2*k*(2*k+1))
        polynomial = add(polynomial, term) if k % 2 == 0 else subtract(polynomial, term)
    k = TAYLOR_DEGREE+1
    following = scale(multiply(term, square), 2*k-1, 2*k*(2*k+1))
    integral = max(0, polynomial[0]-following[1]), polynomial[1]
    need(0 <= integral[0] <= integral[1], "TAYLOR_INTEGRAL_ORDER")
    positive_gelu = add(scale(t, 1, 2), multiply(multiply(t, c), integral))
    return positive_gelu if positive else subtract(positive_gelu, t)


def f32_word_q149(word):
    exponent, fraction = (word >> 23) & 255, word & ((1 << 23)-1)
    need(exponent != 255, "NONFINITE_F32")
    value = fraction if exponent == 0 else ((1 << 23)+fraction) << (exponent-1)
    return -value if word >> 31 else value


def decode(raw, dtype):
    need(dtype in ("F16", "F32"), "EXACT_INPUT_DTYPE")
    width = 2 if dtype == "F16" else 4
    need(len(raw) % width == 0, "INPUT_WORD_ALIGNMENT")
    values = []
    for (word,) in struct.iter_unpack("<H" if width == 2 else "<I", raw):
        if width == 4:
            values.append(f32_word_q149(word))
        else:
            exponent, fraction = (word >> 10) & 31, word & 1023
            need(exponent != 31, "NONFINITE_F16")
            value = fraction << 125 if exponent == 0 else (1024+fraction) << (exponent+124)
            values.append(-value if word >> 15 else value)
    return values


def round_f32(n, shift):
    """Exact binary32 round-to-nearest, ties-to-even; return a Q149 integer.

    This reproduces only the fixed ACT rank-one product then separate base add.
    It is not a model of arbitrary native GEMM or inference roundoff.
    """
    sign = -1 if n < 0 else 1
    target = abs(n) << Q
    largest = f32_word_q149(0x7f7fffff)
    if target > largest << shift:
        need(target < (largest+(1 << (103+Q))) << shift, "F32_ROUND_OVERFLOW")
        return sign*largest
    lo, hi = 0, 0x7f7fffff
    while lo < hi:
        mid = (lo+hi+1) // 2
        if f32_word_q149(mid) << shift <= target:
            lo = mid
        else:
            hi = mid-1
    lower = f32_word_q149(lo)
    if lower << shift == target or lo == 0x7f7fffff:
        return sign*lower
    upper = f32_word_q149(lo+1)
    below, above = target-(lower << shift), (upper << shift)-target
    return sign*(lower if below < above or (below == above and lo % 2 == 0) else upper)


def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def interval_record(value):
    need(value[0] <= value[1], "PUBLIC_INTERVAL_ORDER")
    return {"lower_numerator": str(value[0]), "upper_numerator": str(value[1]),
            "denominator_power_of_two": P}
