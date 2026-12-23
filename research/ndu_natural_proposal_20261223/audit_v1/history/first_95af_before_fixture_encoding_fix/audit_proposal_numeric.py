"""Independent stored F32 arithmetic and bounded F64 summary checks; no ML."""
from fractions import Fraction
import hashlib
import math
import struct

from audit_bundle import descriptor, digest, need
from audit_state import f64_record

HEADS = (('base.head0_w', (16448, 16)), ('base.head0_b', (16448,)))
HEAD_BYTES = 1118464
EPS64 = 2.0**-52
STAT_KEYS = {'shape', 'count', 'bytes', 'sha256', 'finite', 'finite_count',
             'min_f64_bits', 'max_f64_bits', 'l2_f64_bits', 'linf_f64_bits'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def same(actual, expected, message):
    def equal(a, b):
        if type(a) is not type(b):
            return False
        if type(b) is dict:
            return set(a) == set(b) and all(equal(a[k], b[k]) for k in b)
        if type(b) in (list, tuple):
            return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
        return a == b
    need(equal(actual, expected), message)


def f32(value):
    try:
        result = struct.unpack('<f', struct.pack('<f', value))[0]
    except (OverflowError, struct.error) as error:
        raise ValueError('F32 primitive overflow') from error
    need(math.isfinite(result), 'Finite separately rounded F32 primitive')
    return result


def f32_word(value):
    return struct.pack('<f', f32(value))


def f32_record(value):
    need(type(value) is str and len(value) == 8
         and all(c in '0123456789abcdef' for c in value), 'Canonical little-endian F32 scalar')
    result = struct.unpack('<f', bytes.fromhex(value))[0]
    need(math.isfinite(result), 'Finite recorded F32 scalar')
    return result


def f64_word(value):
    need(type(value) in (float, int) and math.isfinite(value), 'Finite exact numeric scalar')
    return struct.pack('>d', float(value)).hex()


def finite_time(value):
    need(type(value) in (float, int) and math.isfinite(value) and value >= 0,
         'Finite nonnegative recorded wall-clock duration')
    return value


def values(raw):
    need(type(raw) is bytes and len(raw) > 0 and len(raw) % 4 == 0,
         'Nonempty complete F32LE words')
    result = tuple(v[0] for v in struct.iter_unpack('<f', raw))
    need(all(math.isfinite(v) for v in result), 'All stored words finite')
    return result


def norm(values_):
    return math.sqrt(math.fsum(v*v for v in values_))


def close_norm(recorded, reference, count):
    """A frozen conservative reduction allowance, not exact Torch reduction replay."""
    need(type(recorded) in (float, int) and math.isfinite(recorded) and recorded >= 0
         and type(count) is int and count > 0, 'Finite nonnegative norm and positive count')
    tolerance = 16*EPS64*count*reference
    need(abs(recorded-reference) <= tolerance,
         'Stored norm differs beyond the fixed F64 reduction allowance')
    return dict(reference=reference, recorded=recorded, absolute_error=abs(recorded-reference),
                allowance=tolerance, exact_reduction_order_replayed=False)


def stat_layout(record, shape):
    need(type(record) is dict and set(record) == STAT_KEYS
         and type(record['shape']) is list and all(type(x) is int for x in record['shape'])
         and record['shape'] == list(shape), 'Exact per-block statistics schema and shape')
    size = math.prod(shape)
    need(type(record['count']) is type(record['bytes']) is type(record['finite_count']) is int
         and record['count'] == record['finite_count'] == size
         and record['bytes'] == 4*size and record['finite'] is True
         and digest(record['sha256']), 'Full finite statistics layout/identity')
    low, high, l2, linf = (f64_record(record[k]) for k in
        ('min_f64_bits', 'max_f64_bits', 'l2_f64_bits', 'linf_f64_bits'))
    need(low <= high and l2 >= 0 and linf == max(abs(low), abs(high)),
         'Consistent extrema and nonnegative norms')
    tolerance = 16*EPS64*size*max(l2, linf)
    need(linf <= l2+tolerance and l2 <= math.sqrt(size)*linf+tolerance,
         'Recorded norm lies within necessary finite-vector bounds')
    return dict(minimum=low, maximum=high, l2=l2, linf=linf)


def verify_stats(record, shape, raw=None, *, bound=None, nonnegative=False):
    result = stat_layout(record, shape)
    if bound is not None:
        need(result['minimum'] >= -bound and result['maximum'] <= bound,
             'Saved or summarized parameter box')
    if nonnegative:
        need(result['minimum'] >= 0, 'Second moment summary is nonnegative')
    if raw is None:
        return dict(saved_arrays_recomputed=False, summary_internal_consistency=True, **result)
    need(len(raw) == record['bytes'] and sha(raw) == record['sha256'],
         'Statistics refer to these exact complete original words')
    vector = values(raw)
    need(min(vector) == result['minimum'] and max(vector) == result['maximum']
         and max(abs(v) for v in vector) == result['linf'], 'Exact saved extrema/Linf')
    checked = close_norm(result['l2'], norm(vector), len(vector))
    return dict(saved_arrays_recomputed=True, norm=checked, **result)


def packed_head(raw, layout):
    need(type(layout) is list and len(layout) == 2 and type(raw) is bytes
         and len(raw) == HEAD_BYTES, 'Complete two-head-block packed artifact')
    result, offset = [], 0
    for row, (name, shape) in zip(layout, HEADS):
        size = 4*math.prod(shape)
        need(type(row) is dict and set(row) == {'name', 'shape', 'offset', 'bytes', 'sha256'}
             and row['name'] == name and row['shape'] == list(shape)
             and all(type(x) is int for x in row['shape'])
             and type(row['offset']) is type(row['bytes']) is int
             and row['offset'] == offset and row['bytes'] == size, 'Exact packed head block order')
        part = raw[offset:offset+size]
        need(row['sha256'] == sha(part), 'Complete head block original identity')
        values(part)
        result.append(part)
        offset += size
    return tuple(result)


def exact_ref(bundle, item, name):
    need(descriptor(item) == bundle.files.get(name), 'Exact retained named artifact descriptor')
    return bundle.read(name)


def clipped_bytes(raw, scale32):
    return b''.join(f32_word(f32(value*scale32)) for value in values(raw))


def adam_constants(step):
    need(type(step) is int and 1 <= step <= 32, 'Fixed Adam step')
    exact = dict(beta1=Fraction(9, 10), beta2=Fraction(999, 1000),
        one_minus_beta1=Fraction(1, 10), one_minus_beta2=Fraction(1, 1000),
        correction1=1-Fraction(9, 10)**step, correction2=1-Fraction(999, 1000)**step,
        learning_rate=Fraction(1, 32), epsilon=Fraction(1, 100000000))
    return {name+'_f32_le': f32_word(float(value)).hex() for name, value in exact.items()}


def verify_adam(record, step):
    expected = adam_constants(step)
    need(type(record) is dict and set(record) == set(expected)|{'step', 'projected_coordinates',
         'moment_reset', 'fused_add_multiply_or_torch_optimizer_used'}
         and type(record['step']) is int and record['step'] == step
         and all(record[k] == v for k, v in expected.items())
         and record['moment_reset'] is False
         and record['fused_add_multiply_or_torch_optimizer_used'] is False,
         'Exact declared Adam scalar words/order/no-reset metadata')
    counts = record['projected_coordinates']
    need(type(counts) is list and len(counts) == 2
         and all(type(v) is int and 0 <= v <= math.prod(shape)
                 for v, (_, shape) in zip(counts, HEADS)), 'Bounded recorded projection counts')
    return expected


def adam_coordinate(parameter, gradient, first, second, step):
    c = {k: f32_record(v) for k, v in adam_constants(step).items()}
    m = f32(f32(first*c['beta1_f32_le'])+f32(gradient*c['one_minus_beta1_f32_le']))
    g2 = f32(gradient*gradient)
    v = f32(f32(second*c['beta2_f32_le'])+f32(g2*c['one_minus_beta2_f32_le']))
    mhat, vhat = f32(m/c['correction1_f32_le']), f32(v/c['correction2_f32_le'])
    denominator = f32(f32(math.sqrt(vhat))+c['epsilon_f32_le'])
    change = f32(c['learning_rate_f32_le']*f32(mhat/denominator))
    proposed = f32(parameter-change)
    return max(-4.0, min(4.0, proposed)), m, v, int(abs(proposed) > 4)


def update_block(old, gradient, new, scale, bound):
    """Reproduce original separate scale*g, sub_, then clamp on every saved word."""
    old_v, grad_v, new_v = values(old), values(gradient), values(new)
    need(len(old_v) == len(grad_v) == len(new_v), 'Whole old/gradient/new block layout')
    scale32 = f32(scale)
    output, differences, projections = bytearray(), [], 0
    for p, g, actual in zip(old_v, grad_v, new_v):
        product = f32(scale32*g)
        proposed = f32(p-product)
        projections += int(abs(proposed) > bound)
        expected = max(-float(bound), min(float(bound), proposed))
        output.extend(f32_word(expected))
        differences.append(f32(actual-p))
    need(bytes(output) == new, 'Every F32 proposal/update/clamp word reproduced exactly')
    return dict(projected_coordinates=projections,
        gradient_reference_l2=norm(grad_v), update_reference_l2=norm(differences),
        coordinates=len(old_v), all_update_words_bitwise_equal=True)
