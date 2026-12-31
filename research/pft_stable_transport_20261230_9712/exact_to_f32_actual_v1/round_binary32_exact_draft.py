"""Source-only draft: exact Fraction -> IEEE binary32 RNE word.
No qualification or execution is reported. This is not a Torch cast proof.
A caller must reject status='overflow' before constructing a candidate.
"""
from fractions import Fraction

INPUT_BITS = 32768
OVERFLOW_MIDPOINT = (1 << 128) - (1 << 103)


def _nearest_even(n, d):
    q, r = divmod(n, d)
    twice = r << 1
    return q + int(twice > d or (twice == d and (q & 1)))


def _finite_value(word):
    exponent = (word >> 23) & 255
    fraction = word & 0x7fffff
    if exponent == 255:
        raise ValueError("NONFINITE_WORD")
    units = fraction if exponent == 0 else (
        ((1 << 23) | fraction) << (exponent - 1))
    if word >> 31:
        units = -units
    return Fraction(units, 1 << 149)


def round_binary32_exact(x, *, zero_sign=0):
    """zero_sign supplies provenance only for exact rational zero.
    Nonzero negative underflow retains its negative sign automatically.
    No float, float64 intermediate, or model/array operation is used.
    """
    if type(x) is not Fraction:
        raise TypeError("EXACT_FRACTION_REQUIRED")
    if type(zero_sign) is not int or zero_sign not in (0, 1):
        raise ValueError("ZERO_SIGN")
    n, d = abs(x.numerator), x.denominator
    if max(n.bit_length(), d.bit_length()) > INPUT_BITS:
        raise ValueError("INPUT_BIT_CAP")
    sign = int(x < 0) if n else zero_sign
    if n >= d * OVERFLOW_MIDPOINT:
        return {"status": "overflow", "bits": (sign << 31) | 0x7f800000,
                "value": None, "error": None}
    if n == 0:
        word = sign << 31
    elif (n << 126) < d:
        # The rounded subnormal significand may equal 2**23:
        # that word is exactly the minimum positive normal.
        m = _nearest_even(n << 149, d)
        word = (sign << 31) | m
    else:
        exponent = n.bit_length() - d.bit_length()
        below = (n < (d << exponent)) if exponent >= 0 else (
            (n << -exponent) < d)
        exponent -= int(below)
        shift = exponent - 23
        m = _nearest_even(n, d << shift) if shift >= 0 else (
            _nearest_even(n << -shift, d))
        if m == (1 << 24):
            m >>= 1
            exponent += 1
        if not (-126 <= exponent <= 127 and (1 << 23) <= m < (1 << 24)):
            raise ArithmeticError("INTERNAL_NORMAL_RANGE")
        word = (sign << 31) | ((exponent + 127) << 23) | (m - (1 << 23))
    value = _finite_value(word)
    return {"status": "finite", "bits": word,
            "value": value, "error": value - x}
