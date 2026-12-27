"""Exact rational -> IEEE binary32 RN-even; no intermediate floating conversion.
This source adds a rational-input quantizer. It does not execute any fixture or
read a checkpoint at import. Exact zero sign is supplied explicitly by caller.
"""
from fractions import Fraction as F

F32_MAX = 0x7f7fffff

def need(ok, message):
    if not ok:
        raise ValueError(message)

def positive_f32_value(bits):
    """Independent exact interpretation of positive finite storage bits."""
    need(type(bits) is int and 0 <= bits <= F32_MAX, "finite positive F32 encoding")
    exponent, fraction = bits >> 23, bits & ((1 << 23) - 1)
    if exponent == 0:
        return F(fraction, 1 << 149)
    significand = (1 << 23) | fraction
    shift = exponent - 150
    return F(significand << shift) if shift >= 0 else F(significand, 1 << (-shift))

def f32_value(bits):
    need(type(bits) is int and 0 <= bits < 1 << 32, "one uint32")
    value = positive_f32_value(bits & 0x7fffffff)
    return -value if bits >> 31 else value

def round_rational_to_f32(value, zero_sign=0):
    """One exact RN-even conversion, rejecting overflow and preserving underflow sign."""
    need(type(value) is F and type(zero_sign) is int and zero_sign in (0, 1), "exact Fraction and explicit zero sign")
    if value == 0:
        return zero_sign << 31
    sign = int(value < 0)
    n, d = abs(value.numerator), value.denominator
    # e is floor(log2(n/d)), derived only from integer lengths and one comparison.
    e = n.bit_length() - d.bit_length()
    below = n < (d << e) if e >= 0 else (n << (-e)) < d
    if below:
        e -= 1
    # Normal spacing is 2**(e-23), clamped at the subnormal spacing 2**-149.
    shift = max(e - 23, -149)
    numerator = n if shift >= 0 else n << (-shift)
    denominator = d << shift if shift >= 0 else d
    quotient, remainder = divmod(numerator, denominator)
    twice = 2 * remainder
    if twice > denominator or (twice == denominator and quotient & 1):
        quotient += 1
    if quotient < 1 << 23:
        need(shift == -149 and quotient >= 0, "subnormal/zero quotient")
        return (sign << 31) | quotient
    if quotient == 1 << 24:
        quotient >>= 1
        shift += 1
    exponent = shift + 150
    if exponent >= 255:
        raise OverflowError("rational value rounds outside finite binary32")
    need(1 <= exponent <= 254 and 1 << 23 <= quotient < 1 << 24,
         "normalized 24-bit rounded significand")
    return (sign << 31) | (exponent << 23) | (quotient - (1 << 23))

def verify_rational_nearest_even(value, bits, zero_sign=0):
    """Independent adjacent-value proof; does not reuse the quantizer's exponent or quotient."""
    need(type(value) is F and type(zero_sign) is int and zero_sign in (0, 1), "exact Fraction and zero sign")
    need(type(bits) is int and 0 <= bits < 1 << 32, "one result uint32")
    expected_sign = int(value < 0) if value else zero_sign
    if bits >> 31 != expected_sign:
        raise ArithmeticError("sign or exact-zero identity mismatch")
    positive = bits & 0x7fffffff
    if positive > F32_MAX:
        raise ArithmeticError("nonfinite result")
    magnitude = abs(value)
    # The virtual next value is 2**128; its midpoint ties to overflow.
    overflow_midpoint = (positive_f32_value(F32_MAX) + F(1 << 128)) / 2
    if magnitude >= overflow_midpoint:
        raise OverflowError("rational input is at or above the finite overflow midpoint")
    current = positive_f32_value(positive)
    distance = abs(magnitude - current)
    if magnitude == 0 and positive != 0:
        raise ArithmeticError("exact zero changed")
    neighbours = []
    if positive:
        neighbours.append(positive - 1)
    if positive < F32_MAX:
        neighbours.append(positive + 1)
    for neighbour in neighbours:
        other_distance = abs(magnitude - positive_f32_value(neighbour))
        if distance > other_distance:
            raise ArithmeticError("a finite adjacent value is nearer")
        if distance == other_distance and positive & 1:
            raise ArithmeticError("midpoint selected odd significand")
    return True
