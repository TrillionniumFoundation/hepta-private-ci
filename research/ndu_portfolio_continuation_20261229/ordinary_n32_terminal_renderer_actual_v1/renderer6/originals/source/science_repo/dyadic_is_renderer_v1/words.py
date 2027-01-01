"""Exact binary32 words for a bounded dyadic mixture; no float arithmetic."""
Q = 1 << 127
UNIT = 1 << 149
MIX_DENOMINATOR_BITS = 276
MAX_NUMERATOR = 1 << MIX_DENOMINATOR_BITS
ABSOLUTE_ERROR_NUMERATOR = 1 << 251


def need(condition, message):
    if not condition:
        raise ValueError(message)


def scaled_word(word, kind):
    """Return U for the exact value U * 2**-149."""
    need(type(word) is int and 0 <= word < 1 << 32, "U32_WORD")
    need(type(kind) is str and kind in ("image", "speech"), "IS_KIND")
    sign, exponent, fraction = word >> 31, (word >> 23) & 255, word & 0x7fffff
    need(exponent < 128 and not (exponent == 127 and fraction),
         "FINITE_UNIT_BINARY32")
    magnitude = fraction if exponent == 0 else ((1 << 23) + fraction) << (exponent - 1)
    need(magnitude <= UNIT and (kind != "image" or sign == 0 or magnitude == 0),
         "MODALITY_VALUE_RANGE")
    return -magnitude if sign else magnitude


def rounded_quotient(numerator, shift):
    """Nearest integer to numerator / 2**shift, with ties to even."""
    need(type(numerator) is int and 0 <= numerator <= MAX_NUMERATOR,
         "NONNEGATIVE_MIX_NUMERATOR")
    need(type(shift) is int and 0 <= shift <= 253, "ROUND_SHIFT")
    quotient = numerator >> shift
    remainder = numerator - (quotient << shift)
    twice = remainder << 1
    divisor = 1 << shift
    return quotient + int(twice > divisor or (twice == divisor and quotient & 1))


def rounded_word(numerator):
    """Correctly round numerator / 2**276 once; canonicalize every zero."""
    need(type(numerator) is int and abs(numerator) <= MAX_NUMERATOR,
         "SIGNED_MIX_NUMERATOR")
    magnitude = abs(numerator)
    if magnitude == 0:
        return 0
    sign = 0x80000000 if numerator < 0 else 0
    if magnitude < 1 << 150:
        mantissa = rounded_quotient(magnitude, 127)
        need(0 <= mantissa <= 1 << 23, "SUBNORMAL_ROUND_RANGE")
        return 0 if mantissa == 0 else sign | mantissa
    leading = magnitude.bit_length() - 1
    exponent = leading - MIX_DENOMINATOR_BITS
    mantissa = rounded_quotient(magnitude, leading - 23)
    if mantissa == 1 << 24:
        mantissa, exponent = 1 << 23, exponent + 1
    need(-126 <= exponent <= 0 and 1 << 23 <= mantissa < 1 << 24,
         "NORMAL_ROUND_RANGE")
    return sign | ((exponent + 127) << 23) | (mantissa - (1 << 23))


def mixed_word(word0, word1, numerator0, kind):
    """Return the actual word and exact absolute error in units of 2**-276."""
    need(type(numerator0) is int and 0 <= numerator0 <= Q, "DYADIC_WEIGHT")
    left, right = scaled_word(word0, kind), scaled_word(word1, kind)
    numerator = numerator0 * left + (Q - numerator0) * right
    need(abs(numerator) <= MAX_NUMERATOR, "MIXTURE_RANGE")
    word = rounded_word(numerator)
    observed = scaled_word(word, kind)
    error = abs((observed << 127) - numerator)
    need(error <= ABSOLUTE_ERROR_NUMERATOR, "SINGLE_ROUND_ERROR_BOUND")
    return word, error
