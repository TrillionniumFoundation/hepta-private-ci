"""Saved-call arithmetic only: stdlib Fraction rounding, no original oracle import."""
from fractions import Fraction
import struct


def prepared_profile(value, target, check):
    check(value['arm'] == target['arm'] and value['input_exponent'] == target['scale'], 'Profile arm and scale')
    check(value['actor_id'] + '.json' == target['profile_name'], 'Profile actor identity')
    weight, bias = value['integer_weight'], value['integer_bias']
    limits, bounds = value['input_abs_limits'], value['accumulator_abs_bounds']
    check(len(weight) == len(limits) == 96 and len(bias) == len(bounds) == 3, 'Integer dimensions')
    check(all(len(row) == 3 for row in weight), 'Weight row dimensions')
    check(all(type(x) is int for row in weight for x in row)
          and all(type(x) is int for x in [*bias, *limits, *bounds]), 'Exact integer coefficients')
    check(all(x >= 0 for x in limits), 'Nonnegative input bounds')
    for j in range(3):
        calculated = abs(bias[j]) + sum(limits[i] * abs(weight[i][j]) for i in range(96))
        check(calculated == bounds[j] and 0 <= calculated <= (1 << 62) - 1, 'Absolute prefix and difference bound')
    return weight, bias, limits, bounds


def exact_vector(bits, arm, scale, check):
    check(arm in ('confidence', 'state', 'blind') and scale in (20, 24), 'Fixed arm and scale')
    check(len(bits) == 96 and all(type(v) is int and 0 <= v < 1 << 64 for v in bits), '96 binary64 bit strings')
    if any((v >> 52) & 2047 == 2047 for v in bits):
        return 12, None
    # Fraction.from_float obtains the exact rational represented by each saved bit
    # string. Fraction.__round__ supplies signed nearest-even independently of
    # the original handwritten dyadic decoder and native bit-shift helper.
    values = [Fraction.from_float(struct.unpack('<d', v.to_bytes(8, 'little'))[0]) for v in bits]
    for i, value in enumerate(values):
        if i == 92:
            continue
        hidden = (arm == 'blind' and i < 90) or (arm != 'confidence' and i >= 93)
        low, high = (0, 0) if hidden else (-1, 1) if i < 16 else (0, 1)
        if not low <= value <= high:
            return 13, None
    if any(values[i] not in (0, 1) for i in (90, 91)) or values[90] + values[91] > 1:
        return 14, None
    if arm != 'blind' and (any(v not in (0, 1) for v in values[16:26]) or sum(values[16:26]) != 1):
        return 15, None
    if abs(values[92]) > 1024:
        return 16, None
    return 0, [round(value * (1 << scale)) for value in values]


def dot_product(vector, prepared, check):
    weight, bias, limits, bounds = prepared
    check(all(abs(x) <= bound for x, bound in zip(vector, limits)), 'Converted input box')
    scores = list(bias)
    for i, value in enumerate(vector):
        for j in range(3):
            product = value * weight[i][j]
            check(-(1 << 63) <= product < (1 << 63), 'Signed product range')
            scores[j] += product
            check(abs(scores[j]) <= bounds[j], 'Every retained prefix bound')
    return scores


def inspect_call(attempt, returned, target, prepared, check):
    case, owned = attempt['case'], attempt['owned']
    observed = returned['observation']
    kind, arm, scale = target['kind'], target['arm'], target['scale']
    check(kind in ('diagnostic', 'actor'), 'Export kind')
    width = 768 if kind == 'diagnostic' else 24
    check(target['output_bytes'] == width, 'Export byte extent')
    source_len, output_len = case.get('source_len', 768), case.get('output_len', width)
    source_null, output_null = case.get('source_null', False), case.get('output_null', False)
    check(type(source_len) is int and type(output_len) is int
          and 0 <= source_len <= 769 and 0 <= output_len <= 769, 'Owned declared lengths')
    check(type(source_null) is bool and type(output_null) is bool, 'Null flags')
    layout = case.get('layout', 'separate')
    positions = {
        'separate': (0, 32, 1, 32, 2), 'unaligned': (0, 33, 1, 35, 2),
        'adjacent_forward': (0, 32, 0, 800, 1),
        'adjacent_reverse': (0, 32 + width, 0, 32, 1),
        'same': (0, 32, 0, 32, 1), 'overlap_forward': (0, 32, 0, 33, 1),
        'overlap_reverse': (0, 33, 0, 32, 1),
    }
    check(layout in positions, 'Owned layout name')
    si, so, oi, oo, count = positions[layout]
    check(so + max(source_len, 768) <= 2048 and oo + max(output_len, width) <= 2048,
          'All source, observed and declared ranges are owned')
    bits = case['bits']
    check(len(bits) == 96 and all(type(v) is int and 0 <= v < 1 << 64 for v in bits), 'Complete saved raw input')
    pages = [bytearray([165]) * 2048 for _ in range(count)]
    pages[si][so:so + 768] = b''.join(v.to_bytes(8, 'little') for v in bits)
    description = dict(layout=layout, allocation_bytes=2048, allocation_count=count,
                       source_allocation=si, source_offset=so, output_allocation=oi, output_offset=oo,
                       source_len=source_len, output_len=output_len, nominal_output_bytes=width,
                       source_null=source_null, output_null=output_null,
                       before_hex=[bytes(v).hex() for v in pages])
    check(owned == description, 'Exact initial input, padding and owned layout')

    status = 0
    for length, null in ((source_len, source_null), (output_len, output_null)):
        if length > 768:
            status = 1 << 32
            break
        if null and length != 0:
            status = 2 << 32
            break
    if not status and source_len and output_len and si == oi:
        if max(so, oo) < min(so + source_len, oo + output_len):
            status = 4 << 32
    if not status and source_len != 768:
        status = 10
    if not status and output_len != width:
        status = 11
    integers, output = None, None
    if not status:
        status, integers = exact_vector(bits, arm, scale, check)
        if status == 0:
            values = dot_product(integers, prepared, check) if kind == 'actor' else integers
            output = b''.join(v.to_bytes(8, 'little', signed=True) for v in values)
            check(len(output) == width, 'Exact converted or score output length')
    reference = dict(returned_u64=status, abi_status=status >> 32, core_status=status & 0xFFFFFFFF,
                     integers=integers, output_hex=None if output is None else output.hex())
    check(attempt['reference'] == reference, 'Saved reference independently agrees')
    if 'planned_u64' in case:
        check(case['planned_u64'] == status, 'Declared priority fixture')
    check(type(observed['returned_u64']) is int and 0 <= observed['returned_u64'] < 1 << 64,
          'Full unsigned return value')
    check(observed['returned_u64'] == status and observed['abi_status'] == status >> 32
          and observed['core_status'] == status & 0xFFFFFFFF, 'Full ABI and Core status')
    if output is not None:
        pages[oi][oo:oo + width] = output
    check(observed['after_hex'] == [bytes(v).hex() for v in pages], 'Every final owned byte; refusals write nothing')
    check(observed['output_hex'] == bytes(pages[oi][oo:oo + width]).hex(), 'Returned output window')
    check(type(observed['ffi_wall_ns']) is int and observed['ffi_wall_ns'] >= 0, 'Saved clock value type')
    return status, observed['ffi_wall_ns']
