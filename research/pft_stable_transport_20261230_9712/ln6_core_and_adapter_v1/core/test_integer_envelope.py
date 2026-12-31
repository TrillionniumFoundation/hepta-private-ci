"""New bounded synthetic qualification; no real parameter/array inputs."""
import argparse
import copy
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import integer_envelope as core

ONE, TWO, THREE = 0x3f800000, 0x40000000, 0x40400000
NEG_TWO, MAX, NEG_MAX = 0xc0000000, 0x7f7fffff, 0xff7fffff
SCALE = 1 << 149
OBSERVATIONS = []
GROUPS = []


def words(values):
    return b''.join(x.to_bytes(4, 'little') for x in values)


def defaults():
    return [bytes(1536), bytes(1536), words([ONE] * 128), bytes(512)]


def binding(buffers):
    lineage = {k: sha256(('synthetic:' + k).encode()).hexdigest()
               for k in core.LINEAGE_KEYS}
    return {'schema': core.BINDING_SCHEMA, 'core_version': core.VERSION,
            'word_format': 'ieee754-binary32-little-endian',
            'scope': copy.deepcopy(core.SCOPE), 'lineage': lineage,
            'inputs': {n: {'bytes': size, 'sha256': sha256(raw).hexdigest()}
                       for n, size, raw in zip(core.NAMES, core.LENGTHS, buffers)}}


def call(label, buffers, bound=None, expected_error=None, trace=None):
    bound = binding(buffers) if bound is None else bound
    trace = {} if trace is None else trace
    original_buffers = tuple(bytes(x) for x in buffers)
    original_binding = copy.deepcopy(bound)
    observation = {'label': label, 'expected_error': expected_error,
                   'attempted': 1, 'returned': 0, 'trace': trace}
    OBSERVATIONS.append(observation)
    try:
        result = core.bound_three_row_head(*buffers, bound, trace)
        observation['returned'] = 1
        observation['result'] = result
    except core.EnvelopeError as error:
        observation['error_type'] = type(error).__name__
        observation['error_code'] = str(error)
        assert expected_error == str(error), (label, str(error), expected_error)
        result = None
    else:
        assert expected_error is None, (label, 'unexpected return')
        assert trace['major_completed'] == core.MAJOR_LEDGER
        assert trace['major_attempted'] == core.MAJOR_LEDGER
        assert trace['returned'] == 1 and trace['status'] == 'completed'
        assert trace['input_hash_completed'] == 4
        assert trace['input_bytes_hashed'] == 4096
        assert result['scope_evidence_verified_by_core'] is False
        assert result['native_population_KL_guarantee'] is False
        assert result['M']['denominator_power_of_two'] == 298
        assert result['KL_upper']['denominator_power_of_two'] == 599
        assert result['KL_upper']['numerator'] == result['M']['upper_numerator'] ** 2
    assert original_buffers == tuple(bytes(x) for x in buffers), label
    assert original_binding == bound, label
    if expected_error and expected_error != 'TRACE_MUST_BE_EMPTY_DICT':
        assert trace['status'] == 'failed' and trace['returned'] == 0, label
    return result, trace


def closed_form(result, expected):
    """Oracle supplied from closed-form fixtures, not core reduction helpers."""
    labels = ('outside', 'row:0', 'row:2502', 'row:4797')
    pairs = [(i, j) for i in range(4) for j in range(i + 1, 4)]
    assert len(result['pairs']) == 6
    lower, upper = [], []
    for record, (i, j) in zip(result['pairs'], pairs):
        a, c, q, root_hi = expected(i, j)
        assert (record['left'], record['right']) == (labels[i], labels[j])
        assert (record['A'], record['C'], record['q']) == (a, c, q)
        assert record['q_squared'] == q * q
        assert record['successor_squared'] == (q + 1) * (q + 1)
        assert record['perfect_square'] == (q == root_hi)
        assert record['lower_numerator'] == abs(a) + q
        assert record['upper_numerator'] == abs(a) + root_hi
        lower.append(abs(a) + q)
        upper.append(abs(a) + root_hi)
    assert result['M']['lower_numerator'] == max(lower)
    assert result['M']['upper_numerator'] == max(upper)


def zero():
    result, _ = call('zero', defaults())
    closed_form(result, lambda i, j: (0, 0, 0, 0))


def signed_zero():
    values = defaults()
    values[1] = words([0x80000000] * 384)
    values[3] = words([0x80000000, 0] * 64)
    result, _ = call('signed_zero', values)
    closed_form(result, lambda i, j: (0, 0, 0, 0))


def beta_only():
    values = defaults()
    values[1] = words(sum(([x] + [0] * 127 for x in (ONE, NEG_TWO, THREE)), []))
    values[2] = bytes(512)
    values[3] = words([TWO] + [0] * 127)
    result, _ = call('beta_only', values)
    coefficients = (0, 1, -2, 3)
    closed_form(result, lambda i, j: (2 * (coefficients[i] - coefficients[j])
                                     * SCALE * SCALE, 0, 0, 0))
    assert result['M']['upper_numerator'] == 10 << 298


def constant_ug():
    values = defaults()
    values[1] = words([ONE] * 128 + [NEG_TWO] * 128 + [THREE] * 128)
    values[2] = words([TWO] * 128)
    result, _ = call('nonzero_constant_ug_projection', values)
    closed_form(result, lambda i, j: (0, 0, 0, 0))


def nonsquare():
    values = defaults()
    values[1] = words([1] + [0] * 383)
    values[2] = words([1] * 128)
    result, _ = call('C127_nonsquare', values)
    coefficients = (0, 1, 0, 0)
    def expected(i, j):
        active = abs(coefficients[i] - coefficients[j])
        return 0, 127 * active, 11 * active, 12 * active
    closed_form(result, expected)
    assert result['M']['lower_numerator'] == 11
    assert result['M']['upper_numerator'] == 12


def nonzero_square():
    values = defaults()
    values[1] = words([1, 0x80000001] + [0] * 382)
    values[2] = words([1] * 128)
    result, _ = call('C256_exact_square', values)
    coefficients = (0, 1, 0, 0)
    def expected(i, j):
        active = abs(coefficients[i] - coefficients[j])
        return 0, 256 * active, 16 * active, 16 * active
    closed_form(result, expected)


def maximum_finite():
    values = defaults()
    values[0] = words([NEG_MAX] * 128 + [MAX] * 128 + [0] * 128)
    values[1] = words([MAX] * 128 + [NEG_MAX] * 128 + [0] * 128)
    values[2] = words([MAX, NEG_MAX] * 64)
    values[3] = words([MAX] * 128)
    result, trace = call('maximum_finite_both_signs', values)
    f = ((1 << 24) - 1) << 253
    coefficients = (0, 2, -2, 0)
    def expected(i, j):
        a = 128 * (coefficients[i] - coefficients[j]) * f * f
        return a, a * a, abs(a), abs(a)
    closed_form(result, expected)
    assert result['M']['lower_numerator'] == 1024 * f * f
    assert trace['max_magnitude_bits'] == 1128


def binding_and_length_rejections():
    values = defaults()
    cases = []
    def edited(label, code, change):
        item = binding(values)
        change(item)
        cases.append((label, code, values, item))
    edited('extra_binding_key', 'BINDING_KEYS', lambda x: x.update(extra=True))
    edited('wrong_schema', 'BINDING_SCHEMA', lambda x: x.update(schema='unknown'))
    edited('wrong_version', 'CORE_VERSION', lambda x: x.update(core_version='v2'))
    edited('wrong_word_format', 'WORD_FORMAT', lambda x: x.update(word_format='big-endian'))
    edited('missing_lineage', 'LINEAGE', lambda x: x['lineage'].pop('parent_sha256'))
    edited('outside_changed', 'SCOPE', lambda x: x['scope'].update(all_outside_rows_unchanged=False))
    edited('outside_empty', 'SCOPE', lambda x: x['scope'].update(outside_rows=0))
    edited('body_changed', 'SCOPE', lambda x: x['scope'].update(body_unchanged=False))
    edited('temperature_changed', 'SCOPE', lambda x: x['scope'].update(temperature='1/2'))
    edited('bool_dimension', 'SCOPE', lambda x: x['scope'].update(hidden_dimension=True))
    edited('row_order_changed', 'SCOPE', lambda x: x['scope'].update(edited_rows=[2502, 0, 4797]))
    edited('epsilon_unknown', 'SCOPE', lambda x: x['scope'].update(layernorm_epsilon='unknown'))
    edited('bias_changed', 'SCOPE', lambda x: x['scope'].update(head_bias_unchanged=False))
    edited('declared_length_bool', 'INPUT_BINDING',
           lambda x: x['inputs']['parent_rows_f32'].update(bytes=True))
    edited('wrong_sha', 'INPUT_SHA256',
           lambda x: x['inputs']['parent_rows_f32'].update(sha256='0' * 64))
    edited('noncanonical_sha', 'INPUT_BINDING',
           lambda x: x['inputs']['parent_rows_f32'].update(sha256='A' * 64))
    for label, first in [('mutable_buffer', bytearray(1536)),
                         ('short_buffer', bytes(1535)), ('long_buffer', bytes(1537))]:
        altered = list(values)
        altered[0] = first
        cases.append((label, 'INPUT_BYTES_OR_LENGTH', altered, binding(values)))
    assert len(cases) == 19
    for label, code, buffers, bound in cases:
        _, trace = call(label, buffers, bound, code)
        assert trace['major_completed']['decoded_values'] == 0, label


def nonfinite_rejections():
    for index, word, completed in [(0, 0x7f800000, 0), (1, 0xff800000, 384),
                                   (2, 0x7fc00001, 768), (3, 0x7f800001, 896)]:
        values = defaults()
        values[index] = words([word]) + values[index][4:]
        _, trace = call('nonfinite_input_' + str(index), values,
                        expected_error='NONFINITE_F32')
        assert trace['major_completed']['decoded_values'] == completed
        assert trace['major_attempted']['decoded_values'] == completed + 1
        assert trace['major_attempted']['isqrt_calls'] == 0


def nonempty_trace():
    trace = {'keep': 'unchanged'}
    call('nonempty_trace', defaults(), expected_error='TRACE_MUST_BE_EMPTY_DICT', trace=trace)
    assert trace == {'keep': 'unchanged'}


def deny_extra_processes(event, args):
    if event in ('subprocess.Popen', 'os.fork', 'os.forkpty', 'os.posix_spawn',
                 'os.exec', 'os.system') or event.startswith('socket.'):
        raise RuntimeError('qualification forbids extra processes/network')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out)
    if out.exists():
        raise ValueError('controls output already exists')
    sys.addaudithook(deny_extra_processes)
    wall0, cpu0 = time.perf_counter(), time.process_time()
    for function in (zero, signed_zero, beta_only, constant_ug, nonsquare,
                     nonzero_square, maximum_finite, binding_and_length_rejections,
                     nonfinite_rejections, nonempty_trace):
        record = {'name': function.__name__, 'status': 'attempted',
                  'api_calls_before': len(OBSERVATIONS)}
        GROUPS.append(record)
        try:
            function()
            record['status'] = 'passed'
        except Exception as error:
            record.update(status='failed', error_type=type(error).__name__, error=str(error))
        record['api_calls_after'] = len(OBSERVATIONS)
    returned = sum(x['returned'] for x in OBSERVATIONS)
    rejected = sum(x.get('error_code') == x['expected_error']
                   for x in OBSERVATIONS if x['expected_error'] is not None)
    passed = (len(GROUPS) == 10 and all(x['status'] == 'passed' for x in GROUPS)
              and len(OBSERVATIONS) == 31 and returned == 7 and rejected == 24)
    result = {'schema': 'pft.ln6.synthetic-qualification.v1',
              'status': 'passed' if passed else 'failed', 'groups': GROUPS,
              'api_calls': len(OBSERVATIONS), 'returned': returned,
              'expected_rejections_observed': rejected, 'observations': OBSERVATIONS,
              'scope': 'synthetic byte fixtures only; no real parameters or model',
              'real_parameter_reads': 0, 'model_calls': 0, 'old_suite_runs': 0,
              'self_cpu_seconds': time.process_time() - cpu0,
              'self_wall_seconds': time.perf_counter() - wall0}
    raw = (json.dumps(result, sort_keys=True, ensure_ascii=True,
                      separators=(',', ':'), allow_nan=False) + '\n').encode('ascii')
    if len(raw) > 262144:
        raise ValueError('CONTROLS_BYTE_CAP')
    with out.open('xb') as handle:
        handle.write(raw)
    print(json.dumps({'status': result['status'], 'groups': len(GROUPS),
                      'api_calls': len(OBSERVATIONS), 'bytes': len(raw),
                      'sha256': sha256(raw).hexdigest()}, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
