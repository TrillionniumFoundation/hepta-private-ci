"""Exact rational IEEE binary32 round-to-nearest, ties-to-even.

No NumPy, host float cast, libm, optimizer, or model calls.  Encoder output
is a uint32 word. The main worker independently reads stored file words
through struct.unpack('<f') and Fraction.from_float.
"""
from fractions import Fraction as F

def _round_even(n, d):
    if n < 0 or d <= 0:
        raise ValueError("nonnegative numerator and positive denominator")
    q, r = divmod(n, d)
    return q + int(2*r > d or (2*r == d and q & 1))

def _pow2(e):
    return F(1 << e) if e >= 0 else F(1, 1 << -e)

def word_fraction(word):
    if not isinstance(word, int) or not 0 <= word <= 0xffffffff:
        raise ValueError("uint32 word required")
    sign = -1 if word >> 31 else 1
    exponent, fraction = (word >> 23) & 255, word & 0x7fffff
    if exponent == 255:
        raise ValueError("nonfinite F32")
    if exponent == 0:
        return sign * F(fraction, 1 << 149)
    return sign * F((1 << 23)+fraction) * _pow2(exponent-150)

def fraction_word(value, zero_word=0):
    value = F(value)
    if value == 0:
        return zero_word if zero_word in (0, 0x80000000) else 0
    sign = 0x80000000 if value < 0 else 0
    value = abs(value)
    n, d = value.numerator, value.denominator
    e = n.bit_length()-d.bit_length()
    if (n < (d << e)) if e >= 0 else ((n << -e) < d):
        e -= 1
    if e < -126:
        q = _round_even(n << 149, d)
        if not 0 <= q <= (1 << 23):
            raise ArithmeticError("subnormal encoding extent")
        return sign | q
    shift = 23-e
    q = _round_even(n << shift, d) if shift >= 0 else _round_even(n, d << -shift)
    if q == (1 << 24):
        q >>= 1
        e += 1
    if e > 127:
        raise OverflowError("rounded candidate would be nonfinite F32")
    if not -126 <= e <= 127 or not (1 << 23) <= q < (1 << 24):
        raise ArithmeticError("normal encoding extent")
    return sign | ((e+127) << 23) | (q-(1 << 23))

def literal_selfcheck():
    """Fifteen fixed functional checks, no model input and no search."""
    cases = [
        (F(0), 0),
        (F(1), 0x3f800000),
        (F(-1), 0xbf800000),
        (F(1, 1 << 149), 1),
        (F(1, 1 << 150), 0),
        (F(3, 1 << 150), 2),
        (F(-1, 1 << 150), 0x80000000),
        (F(1)+F(1, 1 << 24), 0x3f800000),
        (F(1)+F(3, 1 << 24), 0x3f800002),
        (F((1 << 23)-1, 1 << 149), 0x007fffff),
        (F((1 << 24)-1, 1 << 150), 0x00800000),
        (F(1, 1 << 126), 0x00800000),
        (F(((1 << 24)-1) << 104), 0x7f7fffff),
    ]
    for value, expected in cases:
        if fraction_word(value) != expected:
            raise ArithmeticError("literal RN32 boundary check")
    try:
        fraction_word(F(1 << 128))
    except OverflowError:
        pass
    else:
        raise ArithmeticError("finite-overflow rejection check")
    if fraction_word(F(0), 0x80000000) != 0x80000000:
        raise ArithmeticError("preserved original signed zero check")
    return len(cases)+2
