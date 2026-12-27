"""Deterministic binary64 -> binary32 RN-even -> exact binary64, integer arithmetic.

No model access, floating-point conversion, RNG, optimizer, or network execution.
The separately written neighbour check does not reuse the quantizer's shift.
"""
import struct

F32_MAX = 0x7f7fffff

def f64_magnitude(word):
    if type(word) is not int or not 0 <= word < (1 << 64):
        raise ValueError('one uint64 word required')
    exponent = (word >> 52) & 2047
    if exponent == 2047:
        raise ValueError('nonfinite binary64 input')
    fraction = word & ((1 << 52) - 1)
    return fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1)

def f32_magnitude(word):
    if type(word) is not int or not 0 <= word < (1 << 32):
        raise ValueError('one uint32 word required')
    exponent = (word >> 23) & 255
    if exponent == 255:
        raise ValueError('nonfinite binary32 word')
    fraction = word & ((1 << 23) - 1)
    return (fraction << 925) if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1 + 925)

def round_f64_word_to_f32(word):
    """Return finite RN-even binary32 bits, rejecting overflow; preserve zero sign."""
    magnitude = f64_magnitude(word)
    sign = (word >> 63) << 31
    if magnitude == 0:
        return sign
    shift = max(925, magnitude.bit_length() - 24)
    quotient, remainder = divmod(magnitude, 1 << shift)
    halfway = 1 << (shift - 1)
    if remainder > halfway or (remainder == halfway and quotient & 1):
        quotient += 1
    if quotient < (1 << 23):
        return sign | quotient
    if quotient == (1 << 24):
        quotient >>= 1
        shift += 1
    exponent = shift - 925 + 1
    if exponent >= 255:
        raise OverflowError('RN-even binary32 result is not finite')
    if not 1 <= exponent <= 254 or not (1 << 23) <= quotient < (1 << 24):
        raise ArithmeticError('invalid normal rounding state')
    return sign | (exponent << 23) | (quotient - (1 << 23))

def verify_nearest_even(input64, result32):
    """Exact distances to the adjacent finite grid values, including overflow edge."""
    magnitude = f64_magnitude(input64)
    rounded = f32_magnitude(result32)
    if (input64 >> 63) != (result32 >> 31):
        raise ArithmeticError('sign or signed-zero changed')
    positive_word = result32 & 0x7fffffff
    # The virtual successor of maxfinite is 2**128. Its midpoint ties to overflow.
    overflow_midpoint = (f32_magnitude(F32_MAX) + (1 << 1202)) // 2
    if magnitude >= overflow_midpoint:
        raise OverflowError('input rounds beyond finite binary32')
    distance = abs(magnitude - rounded)
    neighbours = []
    if positive_word:
        neighbours.append(positive_word - 1)
    if positive_word < F32_MAX:
        neighbours.append(positive_word + 1)
    for neighbour in neighbours:
        other_distance = abs(magnitude - f32_magnitude(neighbour))
        if distance > other_distance:
            raise ArithmeticError('result is not nearest')
        if distance == other_distance and positive_word & 1:
            raise ArithmeticError('midpoint chose odd significand')
    if magnitude == 0 and positive_word != 0:
        raise ArithmeticError('zero was not preserved')
    return True

def lift_f32_word_to_f64(word):
    """Exact binary64 bit encoding of a finite binary32 word, without arithmetic."""
    magnitude = f32_magnitude(word)
    sign = (word >> 31) << 63
    if magnitude == 0:
        return sign
    shift = magnitude.bit_length() - 53
    quotient, remainder = divmod(magnitude, 1 << shift)
    if remainder or not (1 << 52) <= quotient < (1 << 53):
        raise ArithmeticError('binary32 must be exactly representable as binary64')
    exponent = magnitude.bit_length() - 52
    result = sign | (exponent << 52) | (quotient - (1 << 52))
    if f64_magnitude(result) != magnitude:
        raise ArithmeticError('exact lift mismatch')
    return result

def float64_word(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]

def word_float64(word):
    return struct.unpack('<d', struct.pack('<Q', word))[0]
