"""Exact rational enclosures for the real GELU function and stored binary32 dots.

This is a standard-library mathematical reference. It is neither a native HIA
implementation nor an error bound for any floating-point GELU implementation.
"""
from fractions import Fraction
from math import isqrt
import struct

BITS = 192
SCALE = 1 << BITS
SERIES_CAP = 256
REMAINDER_UNITS = 1 << (BITS - 80)
TAIL_THRESHOLD = Fraction(8)
TAIL_ERROR = Fraction(1, 1 << 32)
F32_UNIT = 1 << 149


def need(condition, message):
    if not condition:
        raise ValueError(message)


def ceil_div(a, b):
    need(type(a) is int and type(b) is int and b > 0, "Integer directed division")
    return -((-a) // b)


def atan_enclosure(q, terms):
    need(type(q) is int and q > 1 and type(terms) is int and terms > 0,
         "Alternating arctangent domain")
    partial = sum(((-1) ** k * Fraction(1, (2*k+1)*q**(2*k+1))
                   for k in range(terms)), Fraction(0))
    next_term = Fraction(1, (2*terms+1)*q**(2*terms+1))
    return ((partial, partial+next_term) if terms % 2 == 0
            else (partial-next_term, partial))


def gaussian_coefficient():
    a, b = atan_enclosure(5, 64), atan_enclosure(239, 20)
    pi_lo, pi_hi = 16*a[0]-4*b[1], 16*a[1]-4*b[0]
    need(3 < pi_lo <= pi_hi < 4, "Machin pi enclosure")
    low_num, low_den = SCALE*SCALE*pi_hi.denominator, 2*pi_hi.numerator
    high_num, high_den = SCALE*SCALE*pi_lo.denominator, 2*pi_lo.numerator
    lo = isqrt(low_num // low_den)
    hi = isqrt(high_num // high_den)
    if hi*hi*high_den < high_num:
        hi += 1
    need(lo*lo*low_den <= low_num and (lo+1)**2*low_den > low_num,
         "Lower reciprocal-root enclosure")
    need(hi*hi*high_den >= high_num and (hi-1)**2*high_den < high_num,
         "Upper reciprocal-root enclosure")
    return (lo, hi), (pi_lo, pi_hi)


COEFFICIENT, PI_BOUNDS = gaussian_coefficient()


class Counts:
    def __init__(self):
        self.values = dict(series_points=0, tail_points=0, zero_points=0,
                           series_terms=0, maximum_series_terms=0,
                           exact_base_dot_multiplications=0,
                           exact_adapter_dot_multiplications=0)

    def add(self, name, amount=1):
        self.values[name] += amount


def gelu_enclosure(x, counts=None):
    need(type(x) is Fraction, "Exact rational preactivation required")
    if x == 0:
        if counts: counts.add("zero_points")
        return Fraction(0), Fraction(0)
    positive = abs(x)
    if positive >= TAIL_THRESHOLD:
        if counts: counts.add("tail_points")
        # t Q(t) <= phi(t) <= exp(-32) < 2^-32 for t >= 8.
        return ((positive-TAIL_ERROR, positive) if x > 0
                else (-TAIL_ERROR, Fraction(0)))
    n, d = positive.numerator, positive.denominator
    t_lo, t_hi = (SCALE*n)//d, ceil_div(SCALE*n, d)
    sum_lo = sum_hi = 0
    for k in range(SERIES_CAP):
        if k % 2:
            sum_lo -= t_hi
            sum_hi -= t_lo
        else:
            sum_lo += t_lo
            sum_hi += t_hi
        num, den = n*n*(2*k+1), d*d*2*(k+1)*(2*k+3)
        next_lo = (t_lo*num)//den
        next_hi = ceil_div(t_hi*num, den)
        need(0 <= next_lo <= next_hi and max(abs(sum_lo), abs(sum_hi), next_hi).bit_length() < 1024,
             "Fixed reference work domain")
        if n*n <= 2*(k+1)*d*d and next_hi <= REMAINDER_UNITS:
            # The following term has sign (-1)^(k+1), with decreasing tail.
            if (k+1) % 2:
                sum_lo -= next_hi
            else:
                sum_hi += next_hi
            used = k+1
            break
        t_lo, t_hi = next_lo, next_hi
    else:
        raise ValueError("Predeclared GELU series cap reached")
    sum_lo = max(0, sum_lo)  # Intersect with the known positive integral domain.
    need(0 <= sum_lo <= sum_hi, "Positive Gaussian integral enclosure")
    c_lo, c_hi = COEFFICIENT
    cdf_lo = max(SCALE//2, SCALE//2+(c_lo*sum_lo)//SCALE)
    cdf_hi = min(SCALE, SCALE//2+ceil_div(c_hi*sum_hi, SCALE))
    need(cdf_lo <= cdf_hi, "Normal CDF intersection")
    g_lo, g_hi = (cdf_lo*n)//d, ceil_div(cdf_hi*n, d)
    if x < 0:
        # G(-t) = G(t)-t; include directed rounding of the rational shift.
        g_lo = (g_lo*d-n*SCALE)//d
        g_hi = ceil_div(g_hi*d-n*SCALE, d)
    if counts:
        counts.add("series_points")
        counts.add("series_terms", used)
        counts.values["maximum_series_terms"] = max(counts.values["maximum_series_terms"], used)
    return Fraction(g_lo, SCALE), Fraction(g_hi, SCALE)


def f32_units(raw):
    need(type(raw) is bytes and len(raw) % 4 == 0, "Binary32 byte layout")
    result = []
    for (bits,) in struct.iter_unpack("<I", raw):
        exponent = (bits >> 23) & 255
        mantissa = bits & ((1 << 23)-1)
        need(exponent != 255, "Nonfinite binary32 source")
        value = mantissa if exponent == 0 else ((1 << 23) | mantissa) << (exponent-1)
        result.append(-value if bits >> 31 else value)
    return result


def exact_preactivation(weight, bias, adapter_a, adapter_b, u, counts=None):
    width = 768
    need(len(weight) == width*width and len(bias) == width and len(u) == width
         and len(adapter_a) == 2*width and len(adapter_b) == 8, "Frozen full-head dimensions")
    lo = [sum(adapter_a[j*width+i]*u[i] for i in range(width)) for j in range(2)]
    out = []
    for j in range(width):
        base = sum(weight[j*width+i]*u[i] for i in range(width)) + bias[j]*F32_UNIT
        if j < 4:
            a = base*F32_UNIT + adapter_b[2*j]*lo[0] + adapter_b[2*j+1]*lo[1]
            out.append(Fraction(a, 1 << 447))
        else:
            out.append(Fraction(base, 1 << 298))
    if counts:
        counts.add("exact_base_dot_multiplications", width*width)
        counts.add("exact_adapter_dot_multiplications", 2*width+8)
    return out


def scale_interval(coefficient, bounds):
    lo, hi = bounds
    need(type(coefficient) is Fraction and type(lo) is Fraction and type(hi) is Fraction and lo <= hi,
         "Exact interval scalar product")
    return ((coefficient*lo, coefficient*hi) if coefficient >= 0
            else (coefficient*hi, coefficient*lo))


def interval_difference(a, b):
    return a[0]-b[1], a[1]-b[0]


def abs_upper(bounds):
    return max(abs(bounds[0]), abs(bounds[1]))
