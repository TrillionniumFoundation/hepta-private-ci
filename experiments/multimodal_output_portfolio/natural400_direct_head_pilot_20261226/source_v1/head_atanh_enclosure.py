"""Rational atanh enclosure for constraint construction; no libm or solver.

The fixed series has an explicit positive tail bound. Nothing in this module
claims to enclose NumPy tanh or IEEE matrix multiplication.
"""
from dataclasses import dataclass
from fractions import Fraction as Q
from head_edit_contracts import rational

TERMS = 64
DYADIC_BITS = 96
ENDPOINT_BITS = 128
MAX_REDUCTIONS = 256


@dataclass(frozen=True)
class AtanhEnclosure:
    argument: Q
    lower: Q
    upper: Q
    terms_per_log: int
    dyadic_bits: int
    range_reductions: int
    exact_series_terms: int


def _log_reduced(t):
    if not 1 <= t < 2:
        raise ValueError("Reduced logarithm domain")
    u = (t - 1) / (t + 1)
    square, power, total = u * u, u, Q(0)
    for j in range(TERMS):
        total += power / (2 * j + 1)
        power *= square
    # power = u**(2*TERMS+1); every omitted odd denominator is >= this one.
    tail = Q(2) * power / ((2 * TERMS + 1) * (1 - square))
    return Q(2) * total, Q(2) * total + tail


def enclose_atanh(value):
    value = rational(value, "atanh argument")
    if abs(value) >= 1:
        raise ValueError("Only finite atanh arguments strictly inside (-1,1)")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > ENDPOINT_BITS:
        raise ValueError("Fixed endpoint construction bit bound")
    sign = -1 if value < 0 else 1
    x = abs(value)
    ratio = (1 + x) / (1 - x)
    k = 0
    while ratio >= 2:
        ratio /= 2
        k += 1
        if k > MAX_REDUCTIONS:
            raise ValueError("Range reduction budget exceeded")
    lo, hi = _log_reduced(ratio)
    # log(2) uses u=1/3. 2 itself is not in [1,2), so use its explicit series.
    u, square, power, s = Q(1, 3), Q(1, 9), Q(1, 3), Q(0)
    for j in range(TERMS):
        s += power / (2 * j + 1)
        power *= square
    log2_lo = 2 * s
    log2_hi = log2_lo + 2 * power / ((2 * TERMS + 1) * (1 - square))
    lo, hi = (lo + k * log2_lo) / 2, (hi + k * log2_hi) / 2
    if sign < 0:
        lo, hi = -hi, -lo
    scale = 1 << DYADIC_BITS
    lower = Q((lo.numerator * scale) // lo.denominator, scale)
    upper = Q(-((-hi.numerator * scale) // hi.denominator), scale)
    return AtanhEnclosure(value, lower, upper, TERMS, DYADIC_BITS, k, 2 * TERMS)
