"""Independent retained loss-qualification arrays and scalar observations."""
import math
import struct

from audit_bundle import descriptor, digest, need
from audit_state import f64_record
from audit_proposal_numeric import EPS64, f32, f32_word, f64_word, same, sha

ARRAYS = {
    'inputs32': ('head_inputs.f32le', 'torch.float32', (38, 16), 'f'),
    'inputs64': ('head_inputs.f64le', 'torch.float64', (38, 16), 'd'),
    'targets': ('token_targets.i64le', 'torch.int64', (38, 64), 'q'),
    'lengths': ('token_lengths.i64le', 'torch.int64', (38,), 'q'),
    'scalar_logits32': ('scalar_logits.f32le', 'torch.float32', (38, 64, 257), 'f'),
    'batched_logits32': ('batched_logits.f32le', 'torch.float32', (38, 64, 257), 'f'),
    'gradient32': ('head_gradient.f32le', 'torch.float32', (279616,), 'f'),
    'gradient64': ('head_gradient.f64le', 'torch.float64', (279616,), 'd')}


def array(bundle, record, key):
    filename, dtype, shape, code = ARRAYS[key]
    name = 'qualification/'+filename
    item = descriptor(record['file'])
    expected = dict(file=bundle.files[name], shape=list(shape), dtype=dtype, byte_order='little',
                    all_original_array_words_retained=True)
    same(record, expected, 'Exact complete saved qualification array metadata')
    need(item == bundle.files[name], 'Qualification array identity')
    raw = bundle.read(name)
    need(len(raw) == struct.calcsize(code)*math.prod(shape), 'Exact raw qualification array byte count')
    parsed = tuple(value[0] for value in struct.iter_unpack('<'+code, raw))
    need(all(math.isfinite(value) for value in parsed), 'Every retained numeric array word finite')
    return raw, parsed


def represented_inputs(site, arrays):
    rows, labels = site['sites']['sites'][:38], site['labels'][:2]
    expected_targets, expected_lengths = [], []
    max32 = max64 = 0.0
    for index, row in enumerate(rows):
        label = labels[index//19]
        expected_targets.extend(list(label)+[256]*(64-len(label)))
        expected_lengths.append(len(label)+1)
        hidden = struct.unpack('<16f', bytes.fromhex(row['state_f32_hex']))
        for j, h in enumerate(hidden):
            sign = row['sign']
            want32 = h if sign == 0 else f32(math.tanh(f32(h+sign*f32((2*j-15)/240))))
            want64 = h if sign == 0 else math.tanh(h+sign*((2*j-15)/240))
            actual32, actual64 = arrays['inputs32'][1][16*index+j], arrays['inputs64'][1][16*index+j]
            error32, error64 = abs(actual32-want32), abs(actual64-want64)
            if sign == 0:
                need(f32_word(actual32) == f32_word(h) and actual64 == h,
                     'Unperturbed input rows equal original public F32 state')
            else:
                need(error32 <= 4*2.0**-24 and error64 <= 8*EPS64,
                     'Saved tanh inputs agree within prospective scalar-libm allowances')
            max32, max64 = max(max32, error32), max(max64, error64)
    same(arrays['targets'][1], tuple(expected_targets), 'All true-token/EOS/padding words')
    same(arrays['lengths'][1], tuple(expected_lengths), 'Every token reduction length')
    return dict(rows=38, F32_tanh_absolute_allowance=4*2.0**-24,
        F64_tanh_absolute_allowance=8*EPS64, max_F32_error=max32, max_F64_error=max64,
        original_public_states_and_training_label_words_bound=True,
        same_library_tanh_instruction_replay=False)


def comparison(record, left, right, atol, rtol):
    need(len(left) == len(right) > 0, 'Complete equal-shaped comparison vectors')
    errors = [abs(a-b) for a, b in zip(left, right)]
    ratios = [error/(atol+rtol*abs(value)) for error, value in zip(errors, right)]
    expected = dict(passed=all(r <= 1 for r in ratios), elements=len(left),
        max_absolute_error_f64_bits=f64_word(max(errors)),
        max_tolerance_ratio_f64_bits=f64_word(max(ratios)), atol=atol, rtol=rtol)
    same(record, expected, 'Complete retained-array numerical comparison and original tolerance')
    need(expected['passed'], 'Every comparison element passes its original numerical limit')
    return expected


def serialized(values):
    rows = []
    for index in range(38):
        tokens = []
        for position in range(64):
            start = (64*index+position)*257
            numbers = values[start:start+257]
            token = max(range(257), key=lambda j: numbers[j])
            if token == 256:
                break
            tokens.append(token)
        rows.append(bytes(tokens).hex())
    return rows


def scalar_case(bundle, result, site, arrays):
    row = bundle.json('qualification/scalar_batched.json', 32768)
    same(result['scalar_batched'], row, 'Full scalar/batched record retained in result')
    basic = {key:row[key] for key in ('passed', 'elements', 'max_absolute_error_f64_bits',
                                     'max_tolerance_ratio_f64_bits', 'atol', 'rtol')}
    compared = comparison(basic, arrays['batched_logits32'][1], arrays['scalar_logits32'][1], 2e-5, 2e-5)
    provenance = []
    for index, entry in enumerate(site['sites']['sites'][:38]):
        raw = arrays['scalar_logits32'][0][index*65792:(index+1)*65792]
        actual = sha(raw)
        need(actual == entry['original_head_sha256'], 'Each scalar row binds original head provenance hash')
        provenance.append(dict(context_index=entry['context_index'], node_index=entry['node_index'],
            sign=entry['sign'], expected=entry['original_head_sha256'], actual=actual, passed=True))
    original, batched = serialized(arrays['scalar_logits32'][1]), serialized(arrays['batched_logits32'][1])
    need(original == batched, 'All 38 original argmax/EOS byte emissions agree')
    expected = dict(compared, rows=38, all_serialized_text_bytes_equal=True,
        original_serialized_hex=original, batched_serialized_hex=batched, original_site_provenance=provenance)
    same(row, expected, 'Complete scalar case schema and byte decisions')
    return dict(rows=38, elements=38*64*257, scalar_row_original_hashes_checked=True,
                argmax_and_EOS_bytes_independently_recomputed=True)


def dtype_case(bundle, result, arrays):
    row = bundle.json('qualification/f32_f64.json', 16384)
    same(result['f32_f64'], row, 'Original dtype-comparison record retained')
    need(set(row) == {'loss', 'gradient', 'loss32_f64_bits', 'loss64_f64_bits',
                     'declared_dtype_comparison_not_derivative_of_discrete_outputs', 'passed'}
         and row['declared_dtype_comparison_not_derivative_of_discrete_outputs'] is True
         and row['passed'] is True, 'Exact dtype-comparison scope')
    loss32, loss64 = f64_record(row['loss32_f64_bits']), f64_record(row['loss64_f64_bits'])
    need(loss32 > 0 and loss64 > 0 and f32(loss32) == loss32, 'Positive represented F32/F64 losses')
    comparison(row['loss'], (loss32,), (loss64,), 2e-5, 2e-4)
    comparison(row['gradient'], arrays['gradient32'][1], arrays['gradient64'][1], 2e-5, 2e-4)
    return dict(complete_gradient_elements=279616, original_tolerances_unchanged=True,
                unretained_F64_logits_or_autograd_derivative_replayed=False)


def formula_case(bundle, result):
    row = bundle.json('qualification/loss_formula.json', 16384)
    same(result['formula'], row, 'Complete retained analytic fixture record')
    required = {'schema', 'passed', 'actual_f64_bits', 'expected_f64_bits', 'absolute_errors',
        'absolute_tolerance', 'padded_gradients_exact_zero', 'full_gradient_sha256',
        'full_fixture_gradient_retained', 'zero_logit_inputs_and_analytic_fixture_reconstructable'}
    need(set(row) == required and row['schema'] == 'natural-proposal-loss-analytic-fixture-v1'
         and row['passed'] is True and row['absolute_tolerance'] == 2e-14
         and row['padded_gradients_exact_zero'] is True and digest(row['full_gradient_sha256'])
         and row['full_fixture_gradient_retained'] is False
         and row['zero_logit_inputs_and_analytic_fixture_reconstructable'] is True,
         'Analytic fixture scope; unretained tensor is not independently observed')
    for name in ('actual_f64_bits', 'expected_f64_bits', 'absolute_errors'):
        need(type(row[name]) is list and len(row[name]) == 4, 'Four analytic scalar observations')
    sigmoid = 1/(1+math.exp(-1))
    expected = (math.log(257)+math.log1p(math.exp(1)), (1/(2*257)+sigmoid)/38,
                ((1/257-1)/2-sigmoid)/38, (1/257-1)/(2*38))
    actual = tuple(f64_record(x) for x in row['actual_f64_bits'])
    original_expected = tuple(f64_record(x) for x in row['expected_f64_bits'])
    same(row['absolute_errors'], [f64_word(abs(a-b)) for a, b in zip(actual, original_expected)],
         'Original analytic comparison arithmetic')
    need(all(abs(a-o) <= 2e-14 and abs(a-e) <= 2e-14 and abs(o-e) <= 2e-14
             for a, o, e in zip(actual, original_expected, expected)), 'Independent four analytic scalar values')
    return dict(analytic_scalar_checks=4, tolerance=2e-14,
        entire_actual_fixture_gradient_not_retained=True,
        actual_padded_zero_observation_and_full_gradient_hash_recorded_only=True)
