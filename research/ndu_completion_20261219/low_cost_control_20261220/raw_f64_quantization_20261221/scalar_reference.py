"""Independent exact rational oracle; NaN payloads are never made into floats."""
from fractions import Fraction
import math
import struct

SCALES = (12, 16, 20, 24, 28)


def validate(bits, scale):
    if type(bits) is not int or not 0 <= bits < (1 << 64):
        raise ValueError("Expected an exact u64 input word")
    if type(scale) is not int or scale not in SCALES:
        raise ValueError("Expected a frozen input scale")


def exact_value(bits):
    """Return the exact finite dyadic, or None for either infinity or any NaN."""
    if type(bits) is not int or not 0 <= bits < (1 << 64):
        raise ValueError("Expected an exact u64 input word")
    exponent = (bits >> 52) & 2047
    fraction = bits & ((1 << 52) - 1)
    if exponent == 2047:
        return None
    numerator = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    if bits & (1 << 63):
        numerator = -numerator
    return (Fraction(numerator << power) if power >= 0
            else Fraction(numerator, 1 << -power))


def reference(bits, scale):
    """Core status and exact q, using Fraction rounding, not the bit-shift RNE."""
    validate(bits, scale)
    exact = exact_value(bits)
    if exact is None:
        return 12, None
    if abs(exact) > 1024:
        return 13, None
    answer = round(exact * (1 << scale))
    if type(answer) is not int or abs(answer) > 1024 * (1 << scale):
        raise ArithmeticError("Exact reference escaped its promised domain")
    return 0, answer


def python_reference(bits, scale):
    """Old finite-domain entrance only; raw nonfinite words are rejected first."""
    status, _ = reference(bits, scale)
    if status:
        raise ValueError("Python floating reference is restricted to valid finite inputs")
    value = struct.unpack("<d", bits.to_bytes(8, "little"))[0]
    return round(math.ldexp(value, scale))


def output_bytes(answer):
    if type(answer) is not int or not -(1 << 63) <= answer < (1 << 63):
        raise ValueError("Expected an exact signed i64 result")
    return answer.to_bytes(8, "little", signed=True)
