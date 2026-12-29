"""Lossless saved-word projection and exact rational accounting primitives."""
from fractions import Fraction
import math
import struct
from reader_io import require, json_bytes
from saved_words import WordArray

BITS = 16384

def ratio(value):
    require(type(value) is Fraction and value.denominator > 0
        and max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= BITS,
        'Finite bounded exact saved-word rational')
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}

def word(value):
    require(type(value) is float and math.isfinite(value), 'Original finite F64 scalar')
    return struct.pack('<d', value).hex()

def number(value):
    if type(value) is Fraction:
        ratio(value); return value
    require(type(value) is float and math.isfinite(value), 'Only actual F64 or original Fraction')
    return Fraction.from_float(value)

def array(value, count):
    require(type(value) is WordArray and value.dtype == '<f8'
        and value.shape == (count,) and value.order == 'C' and len(value.raw) == 8 * count,
        'Full original one-dimensional F64 vector')
    values = tuple(v[0] for v in struct.iter_unpack('<d', value.raw))
    require(all(math.isfinite(v) for v in values), 'All original vector words finite')
    return values

def native_word(value):
    require(type(value) is str and len(value) == 16
        and all(c in '0123456789abcdef' for c in value), 'Original native BE F64 word')
    out = struct.unpack('>d', bytes.fromhex(value))[0]
    require(math.isfinite(out), 'Finite native saved word')
    return out

def project(value):
    if type(value) is float:
        return {'f64_le': word(value), 'original_decimal': repr(value)}
    if type(value) is Fraction:
        return {'exact_rational': ratio(value)}
    if type(value) in (tuple, list):
        require(len(value) <= 4096, 'Bounded scalar metadata vector')
        return [project(v) for v in value]
    if type(value) is dict:
        require(len(value) <= 4096 and all(type(k) is str for k in value),
            'Bounded string-key metadata projection')
        return {k: project(v) for k, v in value.items()}
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError('No automatic reconstruction for ' + type(value).__name__)

def encoded(value):
    return json_bytes(project(value))

def vector_delta(left, right):
    require(len(left) == len(right) and 1 <= len(left) <= 400, 'Same finite saved vector')
    d = tuple(number(y) - number(x) for x, y in zip(left, right))
    return {'delta': d, 'different_words': sum(word(x) != word(y) for x, y in zip(left, right)),
        'maximum_absolute_difference': max(abs(x) for x in d),
        'sum_absolute_difference': sum((abs(x) for x in d), Fraction())}
