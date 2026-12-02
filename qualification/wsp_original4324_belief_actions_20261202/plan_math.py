"""Exact dyadic/log interval arithmetic for the frozen Belief49 action family."""
from fractions import Fraction as F
import math
import struct

BITS = 192
GRID = 1 << BITS
TERMS = 64
MARGIN = F(1, 1 << 30)
U = F(1, 1 << 53)
ETA = F(1, 1 << 1075)
ERROR_EXACT = (100 * U * 392 + 100 * ETA) / (1 - 100 * U)
assert F(9, 4 * 129 * 3**129) < F(1, GRID)


def choose(scores, legal):
    winner = next(i for i, enabled in enumerate(legal) if enabled)
    for i in range(winner + 1, len(scores)):
        if legal[i] and scores[i] > scores[winner]:
            winner = i
    return winner


def words(values):
    return b"".join(struct.pack("<d", float(x)) for x in values).hex()


def directed(value, upward):
    value = F(value)
    result = float(value)
    assert math.isfinite(result)
    if (upward and F(result) < value) or (not upward and F(result) > value):
        result = math.nextafter(result, math.inf if upward else -math.inf)
    assert (F(result) >= value) if upward else (F(result) <= value)
    return result


ERROR_UPPER = directed(ERROR_EXACT, True)


def ceiling_div(a, b):
    assert a >= 0 and b > 0
    return (a + b - 1) // b


def atanh_grid(a, b):
    """Enclose 2*atanh(a/b), for 0<=a/b<=1/3, with integer rounding."""
    assert 0 <= 3 * a <= b
    if a == 0:
        return 0, 0
    lo, hi = a * GRID // b, ceiling_div(a * GRID, b)
    square_lo = lo * lo // GRID
    square_hi = ceiling_div(hi * hi, GRID)
    power_lo, power_hi = lo, hi
    total_lo = total_hi = 0
    for n in range(TERMS):
        denominator = 2 * n + 1
        total_lo += 2 * power_lo // denominator
        total_hi += ceiling_div(2 * power_hi, denominator)
        power_lo = power_lo * square_lo // GRID
        power_hi = ceiling_div(power_hi * square_hi, GRID)
    return total_lo, total_hi + 1


LOG2 = atanh_grid(1, 3)


def log_threshold(q):
    """Exact rational grid enclosure of log((1+q)/(1-q)); no libm premise."""
    q = F(float(q))
    assert 0 <= q < 1
    if q == 0:
        return 0, 0
    numerator = q.denominator + q.numerator
    denominator = q.denominator - q.numerator
    k = max(0, numerator.bit_length() - denominator.bit_length())
    while numerator < denominator << k:
        k -= 1
    while numerator >= denominator << (k + 1):
        k += 1
    scaled_denominator = denominator << k
    assert scaled_denominator <= numerator < 2 * scaled_denominator
    a, b = numerator - scaled_denominator, numerator + scaled_denominator
    assert 3 * a < b
    lo, hi = atanh_grid(a, b)
    return lo + k * LOG2[0], hi + k * LOG2[1]


def inner_rhs(q, terminal):
    lo, hi = log_threshold(q)
    boundary = -F(hi, GRID) if terminal else F(lo, GRID)
    exact = boundary - F(ERROR_UPPER) - MARGIN
    return directed(exact, False), (lo, hi)


def radius(original_belief):
    square = sum(((8 + abs(F(float(x)))) ** 2 for x in original_belief), F(0))
    candidate = math.sqrt(float(square))
    while F(candidate) ** 2 < square:
        candidate = math.nextafter(candidate, math.inf)
    while F(math.nextafter(candidate, -math.inf)) ** 2 >= square:
        candidate = math.nextafter(candidate, -math.inf)
    assert 0 < candidate <= 112
    assert F(math.nextafter(candidate, -math.inf)) ** 2 < square <= F(candidate) ** 2
    return candidate, square


def dyadic_dot(left, right_ratios):
    assert len(left) == len(right_ratios) == 49
    accumulator = exponent = 0
    for value, (rn, re) in zip(left, right_ratios):
        ln, ld = float(value).as_integer_ratio()
        product, pe = ln * rn, ld.bit_length() - 1 + re
        if pe > exponent:
            accumulator <<= pe - exponent
            exponent = pe
        accumulator += product << (exponent - pe)
    return F(accumulator, 1 << exponent)


def ratios(values):
    result = []
    for value in values:
        numerator, denominator = float(value).as_integer_ratio()
        result.append((numerator, denominator.bit_length() - 1))
    return result
