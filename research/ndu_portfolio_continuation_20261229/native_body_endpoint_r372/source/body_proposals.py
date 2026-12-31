"""Exact serialized proposals only; no surrogate body gradient or model execution."""
from fractions import Fraction as F
import json

from head_math import lift_bits, add_bits
from head_contract import model_words, validate_capture
from body_menu import GROUPS, IDS, TICKS, POLL, STEPS, direction


def unpack_inputs(raw):
    if len(raw) != 14112 or raw[:8] != b'HEADIN01':
        raise ValueError('fixed input header')
    if tuple(int.from_bytes(raw[8+4*j:12+4*j], 'big') for j in range(6)) != TICKS:
        raise ValueError('fixed six input lengths')
    pos, cases = 32, []
    for ticks in TICKS:
        rows = []
        for _ in range(ticks):
            row = []
            for _ in range(5):
                word = format(int.from_bytes(raw[pos:pos+8], 'little'), '016x')
                lift_bits(word)
                row.append(word)
                pos += 8
            rows.append(row)
        cases.append(rows)
    if pos != len(raw) or cases[0] != cases[2] or cases[1] != cases[3]:
        raise ValueError('fixed input extent/declared duplicates')
    return cases


def require_body_only(base, candidate):
    old, new = model_words(base), model_words(candidate)
    if base[:198] != candidate[:198] or base[806:] != candidate[806:]:
        raise ValueError('fixed header/physical constants or ninety head parameters changed')
    if len(old) != 166 or len(new) != 166:
        raise ValueError('one shared full model')
    return old, new


def propose(base, index):
    if type(index) is not int or not 0 <= index < len(POLL):
        raise ValueError('fixed proposal index')
    which, step_index, sign = POLL[index]
    step, magnitude_bits = STEPS[step_index]
    if lift_bits(magnitude_bits) != step:
        raise ArithmeticError('fixed dyadic step bits')
    old, new, operations = model_words(base), model_words(base), []
    for i in range(76):
        intended_sign = sign * direction(i, which)
        step_bits = format(int(magnitude_bits, 16) | ((1 << 63) if intended_sign < 0 else 0), '016x')
        new[i] = add_bits(old[i], step_bits)
        actual = lift_bits(new[i]) - lift_bits(old[i])
        # Rejection is honest; no increase of radius or repair of rounded proposals.
        if abs(actual) > 2 * step:
            raise ArithmeticError('actual displacement exceeds fixed conservative trust cap')
        operations.append({'native_index': i, 'old_bits': old[i], 'signed_step_bits': step_bits,
                           'new_bits': new[i], 'actual_delta': actual,
                           'intended_delta': intended_sign * step})
    raw = base[:198] + b''.join(int(w, 16).to_bytes(8, 'little') for w in new)
    require_body_only(base, raw)
    delta = [row['actual_delta'] for row in operations]
    return raw, {'index': index, 'direction': which, 'step': step, 'sign': sign,
                 'operations': operations, 'intended_squared_norm': 76 * step * step,
                 'actual_squared_norm': sum(d*d for d in delta),
                 'actual_infinity_norm': max(abs(d) for d in delta),
                 'changed_body_words': sum(a != b for a, b in zip(old[:76], new[:76])),
                 'changed_by_group': {name: sum(old[i] != new[i] for i in range(lo, hi))
                                      for name, lo, hi in GROUPS},
                 'head_unchanged': True, 'whole_segment_hessian_claim': False,
                 'body_gradient_evaluations': 0}


def parse_capture(raw, model, cases):
    record = json.loads(raw)
    rows = validate_capture(record, model, cases)
    # Native body features may and should be allowed to change.
    # The head-only require_same_features gate is deliberately not applicable.
    return record, rows

