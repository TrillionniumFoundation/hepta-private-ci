"""Exact dyadic parameter arithmetic; no neural or activation execution."""
from fractions import Fraction as F


def pow2(exponent):
    return F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)


def decode(word, width):
    assert width in (16, 32)
    fraction_bits, exponent_bits, bias = (10, 5, 15) if width == 16 else (23, 8, 127)
    assert type(word) is int and 0 <= word < 1 << width
    exponent = (word >> fraction_bits) & ((1 << exponent_bits) - 1)
    fraction = word & ((1 << fraction_bits) - 1)
    assert exponent != (1 << exponent_bits) - 1, 'nonfinite stored parameter'
    if exponent:
        value = F((1 << fraction_bits) | fraction) * pow2(exponent - bias - fraction_bits)
    else:
        value = F(fraction) * pow2(1 - bias - fraction_bits)
    return -value if word >> (width - 1) else value


def even_integer(numerator, denominator):
    assert numerator >= 0 and denominator > 0
    whole, remainder = divmod(numerator, denominator)
    if remainder * 2 > denominator or (remainder * 2 == denominator and whole & 1):
        whole += 1
    return whole


def rne32(value, negative_zero=False):
    """Return IEEE word, including infinity on overflow; exact Fraction input."""
    assert isinstance(value, F) and type(negative_zero) is bool
    sign = int(value < 0 or (value == 0 and negative_zero)) << 31
    value = abs(value)
    if not value:
        return sign
    if value < pow2(-126):
        scaled = value * pow2(149)
        mantissa = even_integer(scaled.numerator, scaled.denominator)
        assert 0 <= mantissa <= 1 << 23
        return sign | mantissa
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    if value < pow2(exponent):
        exponent -= 1
    assert pow2(exponent) <= value < pow2(exponent + 1)
    scaled = value * pow2(23 - exponent)
    mantissa = even_integer(scaled.numerator, scaled.denominator)
    if mantissa == 1 << 24:
        exponent += 1
        mantissa >>= 1
    assert 1 << 23 <= mantissa < 1 << 24
    if exponent > 127:
        return sign | 0x7f800000
    assert exponent >= -126
    return sign | ((exponent + 127) << 23) | (mantissa - (1 << 23))


def widen16(word):
    value = decode(word, 16)
    result = rne32(value, negative_zero=word == 0x8000)
    assert decode(result, 32) == value
    return result


def multiply32(left, right):
    a, b = decode(left, 32), decode(right, 32)
    return rne32(a * b, negative_zero=bool((left ^ right) >> 31))


def add32(left, right):
    a, b = decode(left, 32), decode(right, 32)
    # For RNE exact cancellation is +0, except -0 plus -0 remains -0.
    return rne32(a + b, negative_zero=left == right == 0x80000000)


def check_rounding_cell(value, word, expected_zero_sign):
    """Independent finite-word midpoint check, not the producer quantizer."""
    assert isinstance(value, F) and 0 <= word < 2**32
    positive_word = word & 0x7fffffff
    sign = word >> 31
    if value:
        assert sign == int(value < 0)
    else:
        assert sign == expected_zero_sign and positive_word == 0
    magnitude = abs(value)
    overflow_midpoint = pow2(128) - pow2(103)
    if positive_word == 0x7f800000:
        assert magnitude >= overflow_midpoint
        return
    assert positive_word < 0x7f800000
    number = decode(positive_word, 32)
    if not positive_word:
        assert magnitude <= pow2(-150)
        return
    previous = decode(positive_word - 1, 32)
    following = pow2(128) if positive_word == 0x7f7fffff else decode(positive_word + 1, 32)
    lower, upper = (previous + number) / 2, (number + following) / 2
    assert lower <= magnitude <= upper
    if magnitude == lower or magnitude == upper:
        assert positive_word & 1 == 0, 'nearest-even boundary'


def contract_controls():
    """Fixed edge cases; counted separately from reference parameter rounding."""
    cases = [
        (F(0), False, 0), (F(0), True, 0x80000000),
        (pow2(-150), False, 0), (-pow2(-150), False, 0x80000000),
        (3 * pow2(-150), False, 2), (-3 * pow2(-150), False, 0x80000002),
        (F(1) + pow2(-24), False, 0x3f800000),
        (F(1) + 3 * pow2(-24), False, 0x3f800002),
        (pow2(-126) - pow2(-150), False, 0x00800000),
        (pow2(128) - pow2(103), False, 0x7f800000),
        (-(pow2(128) - pow2(103)), False, 0xff800000),
        (F((1 << 24) - 1) * pow2(104), False, 0x7f7fffff),
    ]
    for value, negative_zero, expected in cases:
        observed = rne32(value, negative_zero)
        assert observed == expected
        check_rounding_cell(value, observed, int(negative_zero))
    assert multiply32(0x80000000, 0x3f800000) == 0x80000000
    assert multiply32(0x80000000, 0xbf800000) == 0
    assert add32(0x80000000, 0x80000000) == 0x80000000
    assert add32(0x80000000, 0) == 0
    assert add32(0x3f800000, 0xbf800000) == 0
    rejected = 0
    for word, width in [(0x7f800000, 32), (0x7fc00000, 32), (0x7c00, 16), (0xfc00, 16)]:
        try:
            decode(word, width)
        except AssertionError:
            rejected += 1
        else:
            raise AssertionError('nonfinite word accepted')
    return {'exact_quantizer_cases': len(cases), 'signed_zero_arithmetic_cases': 5,
            'nonfinite_decode_rejections': rejected, 'independent_midpoint_checks': len(cases)}
