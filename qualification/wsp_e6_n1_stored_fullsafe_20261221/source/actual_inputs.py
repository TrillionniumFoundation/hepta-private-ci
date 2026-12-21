"""Bounded saved-artifact decoding; no norm, model evaluation, or quantization."""
import hashlib
import json
import struct
import zlib
from r4_layout import DIM, SUM_BYTES, MAX_SUM_BITS, INTEGER_BOUND_SHIFT


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    out = {}
    for name, value in pairs:
        need(name not in out, 'duplicate JSON key')
        out[name] = value
    return out


def invalid_constant(value):
    raise ValueError('nonfinite JSON constant ' + value)


def finite_float(text):
    value = float(text)
    need((int.from_bytes(struct.pack('<d', value), 'little') >> 52) & 2047 != 2047,
         'finite JSON floating number')
    return value


def strict_model(raw):
    need(len(raw) <= 192 * 1024, 'compressed model bound')
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    expanded = decoder.decompress(raw, (8 << 20) + 1)
    need(len(expanded) <= 8 << 20 and decoder.eof and not decoder.unused_data
         and not decoder.unconsumed_tail, 'one complete bounded gzip member without trailing bytes')
    model = json.loads(expanded, object_pairs_hook=unique, parse_constant=invalid_constant,
                       parse_float=finite_float)
    need(type(model) is dict and type(model.get('network')) is dict, 'model and network maps')
    return model, len(expanded)


def number_word(value):
    need(type(value) in (int, float), 'numeric JSON weight, not bool')
    try:
        converted = float(value)
        raw = struct.pack('<d', converted)
    except (OverflowError, ValueError, TypeError) as error:
        raise ValueError('finite representable JSON number') from error
    need((int.from_bytes(raw, 'little') >> 52) & 2047 != 2047, 'finite F64 word')
    if type(value) is int:
        need(int(converted) == value, 'JSON integer exactly represented as F64')
    return raw


def extract_head(model):
    network = model['network']
    rows, biases = network.get('w2'), network.get('b2')
    need(type(rows) is list and type(biases) is list and len(rows) == len(biases) == 4, 'four head rows and biases')
    words = []
    for row, bias in zip(rows, biases):
        need(type(row) is list and len(row) == 48, '48 weights per row')
        words.extend(number_word(value) for value in row)
        words.append(number_word(bias))
    return b''.join(words)


def finite_head(raw):
    need(len(raw) == DIM * 8, 'complete196 F64 bytes')
    need(all((word >> 52) & 2047 != 2047 for word in struct.unpack('<196Q', raw)), 'all196 finite')


def f32_exact_word(word):
    need(type(word) is int and 0 <= word < 1 << 32, 'F32 raw unsigned word')
    sign, exponent, fraction = (word >> 31) << 63, (word >> 23) & 255, word & ((1 << 23) - 1)
    need(exponent != 255, 'finite existing F32')
    if exponent:
        return sign | ((exponent + 896) << 52) | (fraction << 29)
    if not fraction:
        return sign
    high = fraction.bit_length() - 1
    return sign | ((high + 874) << 52) | ((fraction - (1 << high)) << (52 - high))


def verify_existing_lift(f32_raw, saved_f64):
    need(len(f32_raw) == 147 * 4 and len(saved_f64) == 147 * 8, 'saved147 representation lengths')
    first, second = struct.unpack('<147I', f32_raw), struct.unpack('<147Q', saved_f64)
    need(all(f32_exact_word(a) == b for a, b in zip(first, second)), 'exact pre-existing F32-to-F64 lift')
    return 147


def cached_sum_bytes(text):
    need(type(text) is str and text.count('/') == 1, 'saved rational string')
    first, second = text.split('/')
    numerator, denominator = int(first), int(second)
    need(str(numerator) == first and str(denominator) == second and numerator >= 0
         and denominator > 0 and denominator & (denominator - 1) == 0, 'canonical nonnegative dyadic scalar')
    power = denominator.bit_length() - 1
    need(power <= 2148, 'representable saved scalar on squared grid')
    total = numerator << (2148 - power)
    need(total.bit_length() <= MAX_SUM_BITS, 'saved full196 bound')
    bound = 1 << INTEGER_BOUND_SHIFT
    comparison = 0 if total == bound else 1 if total < bound else 2
    return total.to_bytes(SUM_BYTES, 'little'), comparison
