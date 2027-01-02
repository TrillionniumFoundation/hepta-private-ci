"""Finite binary16/binary32 words and exact power-of-two downscaling.

This module has no scientific backend and performs no work on import.
"""
import hashlib
import json
import math
from pathlib import Path
import struct


FORMATS = {16: (10, 5, -24, 'e'), 32: (23, 8, -149, 'f')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return {'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def save_json(path, value):
    raw = canonical(value)
    with Path(path).open('xb') as handle:
        handle.write(raw)
    require(Path(path).read_bytes() == raw, 'JSON readback')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON member')
        result[key] = value
    return result


def read_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def units(word, bits=32):
    """Exact signed coefficient in units of the format's minimum subnormal."""
    fraction_bits, exponent_bits, _, _ = FORMATS[bits]
    require(type(word) is int and 0 <= word < 1 << bits, 'word range')
    exponent = (word >> fraction_bits) & ((1 << exponent_bits) - 1)
    fraction = word & ((1 << fraction_bits) - 1)
    require(exponent != (1 << exponent_bits) - 1, 'nonfinite word')
    magnitude = fraction if exponent == 0 else ((1 << fraction_bits) | fraction) << (exponent - 1)
    return -magnitude if word >> (bits - 1) else magnitude


def native_value(word, bits=32):
    return struct.unpack('<' + FORMATS[bits][3], word.to_bytes(bits // 8, 'little'))[0]


def rne_division(numerator, denominator_shift):
    require(numerator >= 0 and denominator_shift >= 0, 'positive exact division')
    if not denominator_shift:
        return numerator
    denominator = 1 << denominator_shift
    quotient, remainder = divmod(numerator, denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and quotient & 1):
        quotient += 1
    return quotient


def scale_word(word, k, bits=32):
    """RN-even-format(x * 2**(-k)), including underflow and signed zero.

    Inputs are finite and k is nonnegative. No new overflow is possible.
    The integer operation does not depend on host F16/F32 arithmetic.
    """
    require(type(k) is int and 0 <= k <= 128, 'fixed downscale exponent range')
    fraction_bits, exponent_bits, _, _ = FORMATS[bits]
    signed = units(word, bits)
    sign = word & (1 << (bits - 1))
    magnitude = abs(signed)
    if not magnitude or k == 0:
        return word
    target_top_bit = magnitude.bit_length() - 1 - k
    lattice_shift = max(0, target_top_bit - fraction_bits)
    rounded = rne_division(magnitude, k + lattice_shift) << lattice_shift
    if not rounded:
        return sign
    if rounded < 1 << fraction_bits:
        return sign | rounded
    stored_shift = rounded.bit_length() - 1 - fraction_bits
    require(rounded % (1 << stored_shift) == 0, 'normal lattice exactness')
    exponent = stored_shift + 1
    require(exponent < (1 << exponent_bits) - 1, 'downscale cannot overflow')
    fraction = (rounded >> stored_shift) - (1 << fraction_bits)
    return sign | (exponent << fraction_bits) | fraction


def independent_scaled_word(word, k, bits=32):
    """Independent host conversion check; the intermediate dyadic is exact F64.

    Original F32/F16 mantissas have at most 24 bits. With k <= 128 their
    downscaled finite range lies inside F64, including the smallest subnormal.
    Execution first verifies the host and Torch RNE/subnormal controls.
    """
    require(0 <= k <= 128, 'independent exponent range')
    value = math.ldexp(native_value(word, bits), -k)
    return int.from_bytes(struct.pack('<' + FORMATS[bits][3], value), 'little')


def word_list(raw, bits=32):
    width = bits // 8
    require(len(raw) % width == 0, 'whole words')
    return [int.from_bytes(raw[i:i + width], 'little') for i in range(0, len(raw), width)]


def bytes_of_words(words, bits=32):
    return b''.join(word.to_bytes(bits // 8, 'little') for word in words)


def exact_scale_from_train(raw, rows=32, columns=768):
    """One exact formula, not an evaluated hyperparameter sweep."""
    require(len(raw) == rows * columns * 4, 'only TRAIN pooled coordinates')
    words = word_list(raw)
    squared_sum = 0
    for word in words:
        coefficient = units(word)
        numerator, denominator = native_value(word).as_integer_ratio()
        require(numerator * (1 << 149) == coefficient * denominator,
                'independent exact F32 decode')
        squared_sum += coefficient * coefficient
    base = rows * columns * (1 << 298)
    above = (squared_sum - 1) // base if squared_sum else 0
    k = (above.bit_length() + 1) // 2
    require(0 <= k <= 128, 'finite F32 mean-square exponent bound')
    require(squared_sum <= base << (2 * k), 'selected scale upper condition')
    require(k == 0 or squared_sum > base << (2 * (k - 1)), 'selected scale minimality')
    return k, {'training_rows': rows, 'coordinates': columns,
               'training_pooled_bytes': len(raw), 'training_pooled_sha256': sha(raw),
               'squared_units_sum_hex': hex(squared_sum),
               'mean_square_denominator_hex': hex(base),
               'k': k, 'alpha_exact': {'numerator': 1, 'denominator_power_of_two': k},
               'upper_condition_verified': True, 'minimality_verified': True,
               'independent_decoded_coordinates': len(words),
               'label_reads_by_scale_function': 0, 'ACT_forwards_by_scale_function': 0}


def safetensors_table(raw):
    require(10 <= len(raw) <= 2 * 1024 * 1024, 'small pinned tensor container')
    size = int.from_bytes(raw[:8], 'little')
    require(2 <= size <= 65536 and 8 + size <= len(raw), 'header size')
    header = read_json(raw[8:8 + size])
    result, spans = {}, []
    for name, spec in header.items():
        if name == '__metadata__':
            require(isinstance(spec, dict) and all(isinstance(v, str) for v in spec.values()), 'metadata')
            continue
        require(set(spec) == {'dtype', 'shape', 'data_offsets'}, 'tensor descriptor')
        dtype, shape = spec['dtype'], spec['shape']
        require(dtype in {'F16', 'F32', 'BOOL'}, 'tensor dtype')
        require(1 <= len(shape) <= 4 and all(type(n) is int and n > 0 for n in shape), 'tensor dimensions')
        width = {'F16': 2, 'F32': 4, 'BOOL': 1}[dtype]
        begin, end = spec['data_offsets']
        require(type(begin) is int and type(end) is int and 0 <= begin <= end <= len(raw) - 8 - size, 'tensor offsets')
        require(end - begin == math.prod(shape) * width, 'tensor byte count')
        data = raw[8 + size + begin:8 + size + end]
        if dtype == 'BOOL':
            require(all(x in (0, 1) for x in data), 'boolean values')
        else:
            for word in word_list(data, 16 if dtype == 'F16' else 32):
                units(word, 16 if dtype == 'F16' else 32)
        result[name] = {'dtype': dtype, 'shape': shape, 'data': data,
                        'absolute_offsets': [8 + size + begin, 8 + size + end]}
        spans.append((begin, end))
    cursor = 0
    for begin, end in sorted(spans):
        require(begin == cursor, 'no tensor gaps or overlaps')
        cursor = end
    require(cursor == len(raw) - 8 - size, 'no unaccounted tensor bytes')
    return result


def get_tensor(table, name, dtype, shape):
    item = table[name]
    require(item['dtype'] == dtype and item['shape'] == shape, 'tensor contract: ' + name)
    return item['data']


def frozen_controls():
    cases = [(32, 0, 1, 0), (32, 0x80000000, 128, 0x80000000),
             (32, 0x3f800000, 1, 0x3f000000), (32, 1, 1, 0),
             (32, 3, 1, 2), (32, 0x80000001, 1, 0x80000000),
             (32, 0x00800000, 1, 0x00400000),
             (32, 0x00800001, 1, 0x00400000),
             (32, 0x007fffff, 1, 0x00400000),
             (32, 0x7f7fffff, 128, 0x3f7fffff),
             (16, 0, 1, 0), (16, 0x8000, 128, 0x8000),
             (16, 0x3c00, 1, 0x3800), (16, 1, 1, 0),
             (16, 3, 1, 2), (16, 0x0400, 1, 0x0200)]
    for bits, word, k, expected in cases:
        require(scale_word(word, k, bits) == expected, 'fixed integer rounding control')
        require(independent_scaled_word(word, k, bits) == expected, 'fixed host rounding control')
    rejects = [(32, 0x7f800000), (32, 0xff800000), (32, 0x7fc00000),
               (16, 0x7c00), (16, 0xfc00), (16, 0x7e00)]
    for bits, word in rejects:
        rejected = False
        try:
            scale_word(word, 1, bits)
        except ValueError:
            rejected = True
        require(rejected, 'nonfinite scaling rejection')
    return {'rounding_cases': len(cases), 'nonfinite_rejections': len(rejects)}
