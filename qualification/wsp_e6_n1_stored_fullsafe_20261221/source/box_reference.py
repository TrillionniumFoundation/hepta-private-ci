"""Exact host specification for the separate F64/dyadic128 planner ABI.

This module prepares expected bytes only. It never substitutes host results for
native execution and never assembles or runs HIA or a scientific model.
"""
from fractions import Fraction
import hashlib
import struct

from box_layout import *
from f32_box_projection import exact_value, floor_word, ceil_word, rn32_word, MIN_VALUE, MAX_VALUE


def exact64(word):
    if not isinstance(word, int) or not 0 <= word < (1 << 64):
        raise ValueError('F64 storage word')
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError('finite F64')
    mantissa = fraction if exponent == 0 else fraction + (1 << 52)
    power = -1074 if exponent == 0 else exponent - 1075
    value = Fraction(mantissa << power) if power >= 0 else Fraction(mantissa, 1 << -power)
    return -value if word >> 63 else value


def exact64_word(value):
    value = Fraction(value)
    word = struct.unpack('<Q', struct.pack('<d', float(value)))[0]
    if exact64(word) != value:
        raise ValueError('fixture is not exactly representable in F64')
    return word


def dyadic128(value):
    value = Fraction(value)
    denominator = value.denominator
    if value < 0 or denominator & (denominator - 1):
        raise ValueError('nonnegative dyadic radius')
    power = denominator.bit_length() - 1
    numerator = value.numerator
    if numerator >= (1 << 128) or power > MAX_DENOMINATOR_POWER:
        raise ValueError('dyadic128 radius exceeds this ABI')
    return numerator & ((1 << 64) - 1), numerator >> 64, power


def radius(lo, hi, power):
    if any(not isinstance(x, int) or not 0 <= x < (1 << 64) for x in [lo, hi, power]):
        raise ValueError('dyadic128 storage words')
    numerator = lo + (hi << 64)
    if power > MAX_DENOMINATOR_POWER or (power and (not numerator or not numerator & 1)):
        raise ValueError('canonical dyadic128 radius')
    return Fraction(numerator, 1 << power)


def rank(word):
    magnitude = word & 0x7fffffff
    if magnitude == 0:
        return F32_MAX_WORD
    return F32_MAX_WORD - magnitude if word >> 31 else F32_MAX_WORD + magnitude


def project(row):
    if len(row) != 5:
        raise ValueError('parent/lo/hi/power/query tuple')
    parent_word, lo, hi, power, query_word = row
    parent, eta, query = exact64(parent_word), radius(lo, hi, power), exact64(query_word)
    if not MIN_VALUE <= query <= MAX_VALUE:
        raise ValueError('query outside finite F32 range')
    left, right = parent - eta, parent + eta
    if left > MAX_VALUE or right < MIN_VALUE:
        raise ArithmeticError('empty F32 interval')
    lower, upper = ceil_word(left), floor_word(right)
    lv, uv = exact_value(lower), exact_value(upper)
    if lv > uv:
        raise ArithmeticError('empty F32 interval')
    if not left <= lv <= uv <= right:
        raise ValueError('exact inward endpoints')
    rounded = rn32_word(query)
    rv = exact_value(rounded)
    stored = lower if rv < lv else upper if rv > uv else rounded
    if not left <= exact_value(stored) <= right:
        raise ValueError('exact original box membership')
    return {'parent_word': parent_word, 'lower_word': lower, 'upper_word': upper,
            'rn32_word': rounded, 'stored_word': stored, 'clipped': stored != rounded,
            'absolute_query_error': abs(exact_value(stored) - query)}


def pack_wire(rows, bindings):
    if len(bindings) != 5 or any(len(x) != 32 for x in bindings):
        raise ValueError('five explicit identity digests')
    body = b''.join(struct.pack('<8Q', i, *row, 0, 0) for i, row in enumerate(rows))
    header = struct.pack('<8Q', MAGIC, VERSION, len(rows), ROW_BYTES, OUTPUT_BYTES, 1, 1, 0)
    header += b''.join(bindings) + hashlib.sha256(body).digest()
    if len(header) != HEADER_BYTES:
        raise ValueError('header size')
    return header + body, header


def expected_output(rows, header):
    out = bytearray(OUTPUT_BYTES)
    head = [0] * 96
    head[0], head[1], head[2] = SUCCESS_MAGIC, VERSION, len(rows)
    head[4], head[5], head[6] = 1, 1, 3 * len(rows)
    head[64:96] = struct.unpack('<32Q', header)
    details = []
    for i, row in enumerate(rows):
        value = project(row)
        query = exact64(row[-1])
        floor, ceil = floor_word(query), ceil_word(query)
        fields = [i, row[0], value['lower_word'], value['upper_word'], value['rn32_word'],
                  value['stored_word'], int(value['clipped']), floor, ceil,
                  int(query - exact_value(floor) == exact_value(ceil) - query),
                  rank(value['lower_word']), rank(value['upper_word']) + 1]
        struct.pack_into('<12Q', out, RESULTS_AT + i * RESULT_ROW_BYTES, *fields)
        head[3] += int(value['clipped'])
        error = value['absolute_query_error']
        details.append({'ordinal': i, 'fields': fields,
                        'absolute_query_error': [error.numerator, error.denominator]})
    # The bounded search counter is qualified separately from semantic output.
    struct.pack_into('<96Q', out, 0, *head)
    return bytes(out), details
