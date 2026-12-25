"""Fixed malformed-contract and bounded-arithmetic refusal matrix."""
import io
import struct
import warnings
import zipfile
from dataclasses import replace
from fractions import Fraction as F
from interval_core import Interval, fraction, MAX_BITS, MAX_OPERATIONS, MAX_TRANSCENDENTALS, point
from model_contract import MISSING, VISIBLE, dyadic_word
from real_functions import RealEngine
from simplex_lp import maximize
from word_io import npy_payload, open_npz, admit
from qualification_semantics import fixture


def npy(shape=(1,), dtype='<f8', fortran=False, body=b'\0'*8):
    header = repr({'descr': dtype, 'fortran_order': fortran, 'shape': shape}).encode('ascii')+b'\n'
    return b'\x93NUMPY\x01\x00'+struct.pack('<H', len(header))+header+body


def zip_fixture(duplicate=False, large=False):
    buffer = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', UserWarning)
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('a.npy', b'0'*(129*1024 if large else 1))
            if duplicate:
                archive.writestr('a.npy', b'1')
    return buffer.getvalue()


def changed_tuple(row, index, value):
    answer = list(row)
    answer[index] = value
    return tuple(answer)


def check(store):
    contexts, head = fixture()
    c = contexts[0]
    tests, engines = [], []
    def make_engine():
        value = RealEngine()
        engines.append(value)
        return value
    def add(name, action):
        tests.append((name, action))
    def context_case(**change):
        return lambda: admit((replace(c, **change),), head, 1)
    add('nonfinite_word', lambda: dyadic_word(0x7ff0000000000000))
    add('negative_unsigned_word', lambda: dyadic_word(-1))
    add('wrong_dtype', lambda: npy_payload(npy(dtype='<i8'), (1,), '<f8'))
    add('truncated_npy', lambda: npy_payload(npy()[:-1], (1,), '<f8'))
    add('duplicate_npz', lambda: open_npz(zip_fixture(duplicate=True)))
    add('encoded_range', context_case(encoded=(F(2),)*5))
    add('unobserved_input_injection', context_case(observed=changed_tuple(c.observed, MISSING[0], F(1))))
    bad_target = changed_tuple(c.targets[0], VISIBLE[0], F(1))
    add('visible_target_mismatch', context_case(targets=(bad_target,)+c.targets[1:]))
    add('negative_probability', context_case(alpha=(F(-1), F(1), F(1))))
    add('probability_not_normalized', context_case(alpha=(F(1),)*3))
    add('wrong_weight_shape', lambda: admit(contexts, replace(head, head_w=()), 1))
    add('weight_outside_box', lambda: admit(contexts, replace(head, head_b=(F(17),)*42), 1))
    add('reversed_interval', lambda: Interval(F(1), F(0)))
    add('division_crossing_zero', lambda: make_engine().div(point(1), Interval(F(-1), F(1))))
    add('log_zero', lambda: make_engine().log_point(F(0)))
    add('exp_outside_domain', lambda: make_engine().exp_point(F(513)))
    add('rational_bit_limit', lambda: fraction(F(1 << MAX_BITS)))
    def exhausted_operations():
        e = make_engine(); e.total_attempted = MAX_OPERATIONS
        return e.add(point(0), point(0))
    def exhausted_transcendentals():
        e = make_engine(); e.transcendentals = MAX_TRANSCENDENTALS
        return e.exp_point(F(0))
    add('operation_quota_injected', exhausted_operations)
    add('transcendental_quota_injected', exhausted_transcendentals)
    add('infeasible_probability_box', lambda: maximize((F(1), F(0)), (F(1), F(1)), (F(1), F(1))))
    add('simplex_width_limit', lambda: maximize((F(0),)*11, (F(0),)*11, (F(1),)*11))
    add('wrong_cohort_count', lambda: admit(contexts, head, 16))
    add('fortran_array', lambda: npy_payload(npy(fortran=True), (1,), '<f8'))
    add('npz_member_limit', lambda: open_npz(zip_fixture(large=True)))
    rows = []
    for index, (name, action) in enumerate(tests):
        engines.clear()
        store.event('refusal_started', index=index, name=name)
        try:
            result = action()
        except (ValueError, TypeError, ArithmeticError, RuntimeError) as error:
            row = {'index': index, 'name': name, 'exception': type(error).__name__, 'message': str(error),
                   'engine_stats_at_refusal': [e.stats() for e in engines],
                   'counter_injected': name.endswith('_injected')}
        else:
            store.event('refusal_unexpected_return', index=index, name=name, result=repr(result))
            raise AssertionError('Frozen refusal returned successfully: '+name)
        store.event('refusal_returned', **row)
        rows.append(row)
    store.save_json('qualification/refusals.json', rows)
    assert len(rows) == 24
    return {'refusals': len(rows), 'quota_cases': 'Explicit counter injection, not two million operations'}
