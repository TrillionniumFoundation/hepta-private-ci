"""Proposed lossless finite-depth dyadic transport; NOT YET EXECUTED/QUALIFIED.

No file, network, random, model, or graph operations. This transports the exact
Fraction values produced elsewhere; it does not evaluate any policy. Bounds are
consequences of the fixed depth-six/full-tree domain, not a probability grid or
a new sampling-law admission. Native array/value-trace parity is still required
before using this format in a scientific run.
"""
from fractions import Fraction
import struct


MAGIC = b'HNDYAD01'
FILE_HEADER = struct.Struct('<8sII')
SCALAR_HEADER = struct.Struct('<BiI')
MIN_EXPONENT = -7518
MAX_EXPONENT = 7179
MAX_MAGNITUDE_BITS = 14698
MAX_MAGNITUDE_BYTES = 1838
MAX_ARRAY_VALUES = 19 * 1317


def need(condition, message):
    if not condition:
        raise ValueError(message)


def canonical_parts(value):
    """Return canonical odd signed coefficient and base-two exponent exactly."""
    need(type(value) in (int, Fraction), 'exact integer/Fraction only; no float conversion')
    value = Fraction(value)
    numerator, denominator = value.numerator, value.denominator
    need(denominator > 0 and denominator & (denominator - 1) == 0,
         'a dyadic exact value is required')
    if numerator == 0:
        return 0, 0
    trailing = (abs(numerator) & -abs(numerator)).bit_length() - 1
    coefficient = numerator >> trailing
    exponent = trailing - (denominator.bit_length() - 1)
    return coefficient, exponent


def checked_parts(value):
    coefficient, exponent = canonical_parts(value)
    need(MIN_EXPONENT <= exponent <= MAX_EXPONENT,
         'value contradicts the fixed finite-depth universal exponent theorem')
    need(abs(coefficient).bit_length() <= MAX_MAGNITUDE_BITS,
         'value contradicts the fixed finite-depth universal coefficient theorem')
    return coefficient, exponent


def encode_values(values):
    """Serialize every value without rounding; zero has one canonical record."""
    need(type(values) in (list, tuple), 'explicit complete value sequence required')
    need(len(values) <= MAX_ARRAY_VALUES, 'bounded complete sequence extent')
    output = bytearray(FILE_HEADER.pack(MAGIC, len(values), 0))
    for value in values:
        coefficient, exponent = checked_parts(value)
        magnitude = abs(coefficient)
        size = (magnitude.bit_length() + 7) // 8
        output.extend(SCALAR_HEADER.pack(int(coefficient < 0), exponent, size))
        output.extend(magnitude.to_bytes(size, 'big'))
    return bytes(output)


def decode_values(raw, expected_count=None):
    """Reject truncation, noncanonical records and extra bytes before return."""
    need(type(raw) is bytes and len(raw) >= FILE_HEADER.size,
         'complete immutable byte packet required')
    magic, count, reserved = FILE_HEADER.unpack_from(raw)
    need(magic == MAGIC and reserved == 0 and count <= MAX_ARRAY_VALUES,
         'registered dyadic packet header')
    need(count <= (len(raw) - FILE_HEADER.size) // SCALAR_HEADER.size,
         'count cannot exceed complete minimum-size records')
    if expected_count is not None:
        need(type(expected_count) is int and count == expected_count,
             'complete externally bound policy/state extent')
    offset, values = FILE_HEADER.size, []
    for _ in range(count):
        need(offset + SCALAR_HEADER.size <= len(raw), 'truncated scalar header')
        negative, exponent, size = SCALAR_HEADER.unpack_from(raw, offset)
        offset += SCALAR_HEADER.size
        need(negative in (0, 1) and MIN_EXPONENT <= exponent <= MAX_EXPONENT,
             'canonical sign and universally bounded exponent')
        need(size <= MAX_MAGNITUDE_BYTES and offset + size <= len(raw),
             'complete universally bounded coefficient bytes')
        field = raw[offset:offset + size]
        offset += size
        magnitude = int.from_bytes(field, 'big')
        if size == 0:
            need(negative == 0 and exponent == 0, 'canonical exact zero')
            values.append(Fraction(0))
            continue
        need(field[0] != 0 and magnitude & 1 == 1,
             'nonzero coefficient has no leading zero and is odd')
        need(magnitude.bit_length() <= MAX_MAGNITUDE_BITS,
             'universal coefficient theorem')
        coefficient = -magnitude if negative else magnitude
        value = (Fraction(coefficient << exponent) if exponent >= 0
                 else Fraction(coefficient, 1 << -exponent))
        values.append(value)
    need(offset == len(raw), 'no trailing or omitted packet bytes')
    return values


def canonical_trace_parts(values):
    """Exact coefficients/exponents only; state IDs/framing remain caller-bound."""
    return [(format(c, 'x'), e) for c, e in map(checked_parts, values)]
