"""Bounded exact word arithmetic for a future conditional-column proposal.

No model, NumPy, cast, solver or side effect is performed on import. A dyadic
proxy selects a direction; exact ORIGINAL F64-column/F32-displacement dot
products decide the conditional word-linear filter. Hard values remain an
independent whole-endpoint obligation.
"""
from fractions import Fraction
from hashlib import sha256
import struct

MAX_COORDINATES = 768 * 2048
CHUNK = 4096
PROXY_BITS = 20
PROXY_SCALE = 1 << PROXY_BITS
EXACT_SLOPE_DENOMINATOR_BITS = 1074 + 149
MAX_EXACT_INTEGER_BITS = 4096


def exact_projection(value):
    """Lossless JSON/typed projection; a tag never substitutes for a float."""
    if type(value) is Fraction:
        return {'exact_fraction': {'numerator': str(value.numerator),
                                   'denominator': str(value.denominator)}}
    if type(value) is tuple:
        return tuple(exact_projection(x) for x in value)
    if type(value) is list:
        return [exact_projection(x) for x in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError('Only explicit string field names')
        return {k: exact_projection(v) for k,v in value.items()}
    if value is None or type(value) in (str, int, bool, bytes):
        return value
    raise TypeError('Exact word-kernel records contain no floating measurements')


def _retained(retain, label, value):
    ack = retain(label, exact_projection(value))
    if (type(ack) is not dict or ack.get('durable') is not True
            or type(ack.get('sha256')) is not str or len(ack['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in ack['sha256'])):
        raise ValueError('Complete block needs an actual durable caller ACK')
    return ack


def _data(raw, width, count):
    if (type(raw) is not bytes or type(count) is not int
            or not 1 <= count <= MAX_COORDINATES or len(raw) != count * width):
        raise ValueError('Complete bounded original words and coordinate count')
    return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def _f64_parts(word):
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError('Finite original conditional F64 column')
    return (-1 if word >> 63 else 1), exponent, fraction


def _ceiling_power(word):
    _, exponent, fraction = _f64_parts(word)
    if exponent:
        return exponent - 1023 + (1 if fraction else 0)
    if not fraction:
        return 0
    floor = fraction.bit_length() - 1 - 1074
    return floor + (1 if fraction & (fraction - 1) else 0)


def _rounded_proxy(word, scale_exponent):
    sign, exponent, fraction = _f64_parts(word)
    mantissa = fraction if exponent == 0 else (1 << 52) | fraction
    power = (-1074 if exponent == 0 else exponent - 1075) + PROXY_BITS - scale_exponent
    if power >= 0:
        magnitude = mantissa << power
    else:
        shift = -power
        if shift >= 54:
            magnitude = 0
        else:
            magnitude, remainder = divmod(mantissa, 1 << shift)
            half = 1 << (shift - 1)
            if remainder > half or (remainder == half and magnitude & 1):
                magnitude += 1
    if magnitude > PROXY_SCALE:
        raise ArithmeticError('Predeclared power normalization and proxy magnitude')
    return sign * magnitude


def proxy_column(raw_f64, count, *, check):
    """Exact nearest/even q=round(g*2**(20-k)); k=ceil(log2(maxabs g))."""
    identity = _data(raw_f64, 8, count)
    greatest = 0
    for start in range(0, count, CHUNK):
        check()
        for (word,) in struct.iter_unpack('<Q', raw_f64[8*start:8*min(count,start+CHUNK)]):
            _f64_parts(word)
            greatest = max(greatest, word & ((1 << 63) - 1))
    exponent = _ceiling_power(greatest)
    output = bytearray(4 * count)
    for start in range(0, count, CHUNK):
        check()
        for offset, (word,) in enumerate(struct.iter_unpack('<Q', raw_f64[8*start:8*min(count,start+CHUNK)])):
            struct.pack_into('<i', output, 4*(start+offset), _rounded_proxy(word, exponent))
    data = bytes(output)
    return {'schema': 'ndu.shared-W.word-proxy-column.v1', 'input': identity,
            'count': count, 'scale_power_of_two_exponent': exponent,
            'proxy_bits': PROXY_BITS, 'proxy_i32le': data,
            'proxy_identity': {'bytes': len(data), 'sha256': sha256(data).hexdigest()},
            'all_zero': greatest == 0, 'rounding': 'exact integer nearest/even',
            'is_original_conditional_gradient': False}


def exact_proxy_gram(columns, count, *, check, retain_block):
    """At most15*N bounded integer products, no F64 dot or Fraction accumulation."""
    if type(columns) is not tuple or len(columns) != 5:
        raise ValueError('Exactly five original-order proxy columns')
    identities = tuple(_data(raw, 4, count) for raw in columns)
    totals = [[0 for _ in range(5)] for _ in range(5)]
    blocks = 0
    for start in range(0, count, CHUNK):
        check(); stop = min(count, start + CHUNK)
        values = tuple(tuple(x[0] for x in struct.iter_unpack('<i', raw[4*start:4*stop])) for raw in columns)
        if any(abs(x) > PROXY_SCALE for row in values for x in row):
            raise ValueError('Proxy signed-integer range')
        partial = []
        for i in range(5):
            for j in range(i, 5):
                product = sum(x*y for x,y in zip(values[i], values[j]))
                totals[i][j] += product
                if abs(totals[i][j]) > count * (1 << (2 * PROXY_BITS)):
                    raise ArithmeticError('Exact Gram static integer bound')
                totals[j][i] = totals[i][j]
                partial.append((i,j,product))
        blocks += 1
        _retained(retain_block, 'word_gram.block', {'start': start, 'stop': stop,
            'input_column_identities': identities, 'partial_numerators': tuple(partial),
            'cumulative_numerators': tuple(tuple(row) for row in totals)})
    denominator = 1 << (2 * PROXY_BITS)
    gram = tuple(tuple(Fraction(x, denominator) for x in row) for row in totals)
    return {'gram': gram, 'input_column_identities': identities,
            'exact_numerators': tuple(tuple(row) for row in totals),
            'denominator': denominator, 'coordinates': count, 'blocks': blocks,
            'integer_products': 15 * count, 'original_gradient_Gram_claimed': False}


def _f64_fixed(word):
    sign, exponent, fraction = _f64_parts(word)
    return sign * (fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1))


def _f32_fixed(word):
    exponent, fraction = (word >> 23) & 255, word & ((1 << 23) - 1)
    if exponent == 255:
        raise ValueError('Finite actual old/trial F32 weight words')
    magnitude = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    return -magnitude if word >> 31 else magnitude


def exact_actual_slopes(columns_f64, before_f32, after_f32, count, *, check, retain_block):
    """Exact sum of original g_word*(trial_word-before_word), not an FD."""
    if type(columns_f64) is not tuple or len(columns_f64) != 5:
        raise ValueError('Five complete ORIGINAL conditional columns')
    identities = tuple(_data(raw, 8, count) for raw in columns_f64)
    before_id, after_id = _data(before_f32, 4, count), _data(after_f32, 4, count)
    totals, blocks = [0] * 5, 0
    for start in range(0, count, CHUNK):
        check(); stop = min(count, start + CHUNK)
        old = struct.iter_unpack('<I', before_f32[4*start:4*stop])
        new = struct.iter_unpack('<I', after_f32[4*start:4*stop])
        displacement = tuple(_f32_fixed(y[0]) - _f32_fixed(x[0]) for x,y in zip(old,new))
        partial = []
        for i, raw in enumerate(columns_f64):
            words = struct.iter_unpack('<Q', raw[8*start:8*stop])
            value = sum(_f64_fixed(w[0]) * dx for w,dx in zip(words,displacement))
            totals[i] += value
            if abs(totals[i]).bit_length() > MAX_EXACT_INTEGER_BITS:
                raise ArithmeticError('Fixed exact word-dot bit budget')
            partial.append(value)
        blocks += 1
        _retained(retain_block, 'word_slopes.block', {'start': start, 'stop': stop,
            'original_column_identities': identities, 'old_W': before_id, 'trial_W': after_id,
            'partial_numerators': tuple(str(x) for x in partial),
            'cumulative_numerators': tuple(str(x) for x in totals),
            'common_denominator_power': EXACT_SLOPE_DENOMINATOR_BITS})
    slopes = tuple(Fraction(x, 1 << EXACT_SLOPE_DENOMINATOR_BITS) for x in totals)
    return {'original_column_identities': identities, 'old_W': before_id, 'trial_W': after_id,
            'exact_original_word_slopes': slopes, 'coordinates': count, 'blocks': blocks,
            'integer_products': 5 * count, 'J_strict_H_weak': totals[0] > 0 and all(x >= 0 for x in totals[1:]),
            'word_change': before_f32 != after_f32, 'real_hard_gradient_claimed': False,
            'hard_endpoint_improvement_claimed': False}
