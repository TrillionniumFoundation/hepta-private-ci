"""One independent explicit numerical profile,84 controls then126 fixed rows.

This is not the earlier Torch2.11 experiment or a replay of its unknown cloud
request. All rows are old development data. The target remains the original
current-RAW correctness/cost proxy, not financial profit or NDU.
"""
import time
ENTRY_WALL = time.monotonic()
import argparse
import ctypes
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import traceback

import bindings as original
from format_words import (canonical, exact_scale_from_train, frozen_controls,
                          get_tensor, native_value, pin, read_json, require,
                          safetensors_table, save_json, sha, units, word_list)
from numeric_head import Head, array_bytes, inspect_backend


VARIANTS = ('RAW_ORIGINAL', 'COMPACT_ORIGINAL', 'COMPACT_POOLED_RAW_CONFIDENCE',
            'RAW_TRAIN_RMS_POWER2', 'COMPACT_TRAIN_RMS_POWER2_RAW_CONFIDENCE')
SUFFIXES = ('Z256.f32le', 'H256.f32le', 'BASE_ACT2.f32le',
            'CURRENT_ACT2.f32le', 'INNER1.f32le', 'OUTER2.f32le')
COUNTS = {key: 0 for key in ('ACT_rows_started', 'ACT_rows_completed', 'W1_linear_rows',
    'GELU_rows', 'base_W2_rows', 'adapter_A_rows', 'adapter_B_rows', 'final_add_rows',
    'F32_multiply_elements_attempted', 'F32_add_elements_attempted',
    'F32_multiply_array_calls', 'F32_add_array_calls', 'balanced_reduction_levels',
    'GELU_erf64_calls_attempted', 'finite_intermediate_array_checks',
    'GELU_point_bridge_words_checked', 'control_rows_completed',
    'remaining_variant_rows_completed', 'control_comparison_words',
    'qualified_reference_comparison_words', 'scale_formula_calls',
    'variant_input_rows_sealed', 'decision_constant_baseline_rows',
    'backbone_rows', 'NN_backward', 'optimizer_steps', 'parameter_edits',
    'evaluated_scale_grid_points', 'new_ACT_outputs_read_before_program_commit',
    'new_exact_cube_or_norm_recomputations')}


def guard():
    require(time.process_time() <= 29.5, '30CPU scientific limit cooperative guard')
    require(time.monotonic()-ENTRY_WALL <= 59.5, '60wall scientific limit cooperative guard')


def timed(phases, label, start):
    phases[label] = {'CPU_seconds': time.process_time()-start[0],
                     'wall_seconds': time.monotonic()-start[1]}


def started():
    return time.process_time(), time.monotonic()


def ordered_f32(word):
    return (0xffffffff ^ word) if word & 0x80000000 else (word | 0x80000000)


def compare_words(out, label, observed, reference, row_width, count_key):
    """Every difference stored: exact2^-149 integer delta, XOR and ordered ULP."""
    require(len(observed) == len(reference) and len(observed) % (4*row_width) == 0, 'complete comparison dimensions')
    actual, expected = word_list(observed), word_list(reference)
    delta = [units(a)-units(b) for a, b in zip(actual, expected)]
    xor = [a ^ b for a, b in zip(actual, expected)]
    ulp = [abs(ordered_f32(a)-ordered_f32(b)) for a, b in zip(actual, expected)]
    COUNTS[count_key] += len(actual)
    files = {}
    payloads = {'DELTA_2m149.json': canonical([hex(d) for d in delta]),
                'XOR.u32le': struct.pack('<'+'I'*len(xor), *xor),
                'ORDERED_ULP.u32le': struct.pack('<'+'I'*len(ulp), *ulp)}
    for suffix, data in payloads.items():
        path = out/(label+'.'+suffix)
        with path.open('xb') as handle:
            handle.write(data)
        files[suffix] = pin(path)
    equal_actions = None
    if row_width == 2:
        equal_actions = []
        for offset in range(0, len(actual), 2):
            a = actual[offset:offset+2]; b = expected[offset:offset+2]
            equal_actions.append((0 if units(a[0]) >= units(a[1]) else 1)
                                 == (0 if units(b[0]) >= units(b[1]) else 1))
    return {'words': len(actual), 'row_width': row_width, 'rows': len(actual)//row_width,
        'actual': {'bytes': len(observed), 'sha256': sha(observed)},
        'reference': {'bytes': len(reference), 'sha256': sha(reference)},
        'bit_identical_words': sum(a == b for a, b in zip(actual, expected)),
        'maximum_absolute_difference': original.dyadic(max(map(abs, delta), default=0), -149),
        'maximum_ordered_ULP_distance': max(ulp, default=0),
        'ULP_definition': 'Monotone ordered F32 encodings; -0 and+0 are one representation step apart.',
        'exact_absolute_limit': original.dyadic(1, -10), 'relative_tolerance': 0,
        'all_words_within_2m10': all(abs(d) <= (1 << 139) for d in delta),
        'equal_argmax_rows': sum(equal_actions) if equal_actions is not None else None,
        'all_argmax_equal': all(equal_actions) if equal_actions is not None else None,
        'complete_difference_files': files,
        'PASS_legacy_control': all(abs(d) <= (1 << 139) for d in delta) and
                               equal_actions is not None and all(equal_actions)}


def gelu_point_bridge(z_raw, h_raw):
    z, h = word_list(z_raw), word_list(h_raw)
    require(len(z) == len(h) == 256, 'one actual z/h pair')
    differences = [abs(units(b)-max(0, units(a))) for a, b in zip(z, h)]
    COUNTS['GELU_point_bridge_words_checked'] += 256
    return {'all256_exactly_within_half_of_ReLU': all(d <= (1 << 148) for d in differences),
        'maximum_absolute_difference_from_ReLU': original.dyadic(max(differences), -149),
        'z_words_sha256': sha(z_raw), 'h_words_sha256': sha(h_raw),
        'consequence_if_true': '|h-realGELU(z)|<1 for these actual finite paired F32 words only.',
        'global_backend_activation_error_proved': False}


def build_parameters(np, raws):
    head = safetensors_table(raws['actual_act_head.safetensors'])
    adapter = safetensors_table(raws['current_adapter.safetensors'])
    require(set(head) == {'temperature', 'act_head.0.weight', 'act_head.0.bias', 'act_head.2.weight', 'act_head.2.bias'}, 'complete actual head tensor set')
    require(set(adapter) == {'model.scorer.1.A', 'model.scorer.1.B', 'model.scorer.3.A',
                            'model.scorer.3.B', 'model.act_head.2.A', 'model.act_head.2.B'}, 'complete original adapter tensor set')
    get_tensor(head, 'temperature', 'F32', [3])
    specs = [('W1', head, 'act_head.0.weight', 'F16', [256, 772]),
             ('b1', head, 'act_head.0.bias', 'F16', [256]),
             ('W2', head, 'act_head.2.weight', 'F16', [2, 256]),
             ('b2', head, 'act_head.2.bias', 'F16', [2]),
             ('A', adapter, 'model.act_head.2.A', 'F32', [1, 64]),
             ('B', adapter, 'model.act_head.2.B', 'F32', [2, 1])]
    arrays, original_storage = {}, {}
    for name, table, key, dtype, shape in specs:
        raw = get_tensor(table, key, dtype, shape)
        value = np.frombuffer(raw, dtype='<f2' if dtype == 'F16' else '<f4').astype(np.float32).reshape(shape)
        array_bytes(np, value)
        arrays[name], original_storage[name] = value, raw
    return arrays, original_storage


def hypothetical_matrix_rounding(out, w1_bytes, k_raw, k_compact):
    pool16 = b''.join(w1_bytes[row*772*2:(row*772+768)*2] for row in range(256))
    pool32 = b''.join(struct.pack('<f', native_value(w, 16)) for w in word_list(pool16, 16))
    all_squared = sum(units(w, 16)**2 for w in word_list(w1_bytes, 16))
    pool_squared = sum(units(w, 16)**2 for w in word_list(pool16, 16))
    results = {}
    for label, k in [('RAW', k_raw), ('COMPACT', k_compact)]:
        _, r16 = original.exact_scale_bytes(pool16, k, 16, row_width=768)
        _, r32 = original.exact_scale_bytes(pool32, k, 32, row_width=768)
        results[label] = {'gain_k': k, 'F16_hypothetical_W1': r16, 'F32_hypothetical_W1': r32,
            'exact_real_relative_W1_edit_squared': original.packed_fraction(Fraction(pool_squared*((1 << k)-1)**2, all_squared*(1 << (2*k)))),
            'possible_effective_coordinates': 256*768, 'actual_parameter_assignments': 0,
            'outside_P64_rank_one_profile_if_nonzero': k != 0 and pool_squared != 0,
            'floating_graphwise_equivalence_claimed': False}
        guard()
    save_json(out/'HYPOTHETICAL_W1_ROUNDING_PRIVATE.json', results)
    return pin(out/'HYPOTHETICAL_W1_ROUNDING_PRIVATE.json')


def run(root, out, plan, plan_raw):
    require(plan['status'] == 'FROZEN_AFTER_PARENT_REVIEW', 'reviewed new protocol, not old cloud protocol')
    require(plan['scientific_executions_started'] == 0 and list(plan['variants']) == list(VARIANTS), 'one fixed new-profile attempt')
    for name, expected in plan['source_pins'].items():
        require(pin(root/name) == expected, 'complete bound source:'+name)
    raws = {}
    for name, expected in plan['input_pins'].items():
        require(pin(root/'inputs'/name) == expected, 'complete bound input:'+name)
        raws[name] = (root/'inputs'/name).read_bytes()
    save_json(out/'SCIENTIFIC_STARTED.json', {'protocol_sha256': sha(plan_raw), 'source': pin(Path(__file__)), 'counts': dict(COUNTS), 'one_attempt': True})
    phases = {}; start = started()
    binding, capture = original.check_binding(raws, plan)
    slice_identity = original.inspect_head_slice(raws)
    correct, target_authority = original.bind_targets(raws, binding)
    save_json(out/'TARGET_AUTHORITY_PRIVATE.json', dict(target_authority, correctness=correct))
    profile = read_json((root/'BACKEND_PROFILE.json').read_bytes())
    for name in ('CUDA_VISIBLE_DEVICES', 'HIP_VISIBLE_DEVICES', 'ROCR_VISIBLE_DEVICES'):
        os.environ[name] = ''
    for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[name] = '1'
    import numpy as np
    backend = inspect_backend(np, profile)
    require(backend['Torch_imported'] is False, 'no Torch import')
    format_controls = frozen_controls()
    arrays, parameter_storage = build_parameters(np, raws)
    before_parameters = {name: sha(array_bytes(np, value)) for name, value in arrays.items()}
    model = Head(np, arrays, COUNTS)
    timed(phases, 'inputs_targets_and_new_backend_admission', start); guard()

    start = started()
    raw_x, compact_x = raws['RAW_INPUT772.f32le'], raws['COMPACT_INPUT772.f32le']
    raw_pool, compact_pool = original.pooled_bytes(raw_x), original.pooled_bytes(compact_x)
    k_raw, raw_certificate = exact_scale_from_train(raw_pool[:32*768*4])
    k_compact, compact_certificate = exact_scale_from_train(compact_pool[:32*768*4])
    COUNTS['scale_formula_calls'] = 2
    scaled_raw, raw_rounding = original.exact_scale_bytes(raw_pool, k_raw, row_width=768)
    scaled_compact, compact_rounding = original.exact_scale_bytes(compact_pool, k_compact, row_width=768)
    variant_inputs = {'RAW_ORIGINAL': raw_x, 'COMPACT_ORIGINAL': compact_x,
        'COMPACT_POOLED_RAW_CONFIDENCE': original.combine_input(compact_pool, raw_x),
        'RAW_TRAIN_RMS_POWER2': original.combine_input(scaled_raw, raw_x),
        'COMPACT_TRAIN_RMS_POWER2_RAW_CONFIDENCE': original.combine_input(scaled_compact, raw_x)}
    program = {'schema': 'hepta.act.explicit-numeric-fixed-program.v1', 'protocol_sha256': sha(plan_raw),
        'source': pin(Path(__file__)), 'profile_sha256': sha((root/'BACKEND_PROFILE.json').read_bytes()),
        'scale_certificates': {'RAW': raw_certificate, 'COMPACT': compact_certificate},
        'input_rounding': {'RAW': raw_rounding, 'COMPACT': compact_rounding},
        'variants': {name: {'bytes': len(data), 'sha256': sha(data)} for name, data in variant_inputs.items()},
        'new_head_outputs_read_before_commit': 0, 'selection': 'NONE; fixed method and fixed control gate',
        'target_authority': target_authority, 'all42_rows_previously_consumed': True,
        'new_weights_created': False, 'original_Torch_cloud_request_replayed': False}
    for name, data in variant_inputs.items():
        with (out/(name+'.INPUT772.f32le')).open('xb') as handle:
            handle.write(data)
        COUNTS['variant_input_rows_sealed'] += 42
    save_json(out/'PROGRAM_COMMIT.json', program)
    constant_controls = {'ALWAYS_ACT': original.summarize([0]*42, correct),
                         'ALWAYS_ESCALATE': original.summarize([1]*42, correct)}
    COUNTS['decision_constant_baseline_rows'] = 84
    save_json(out/'CONSTANT_DECISION_CONTROLS.json', constant_controls)
    timed(phases, 'TRAIN_only_gains_and_all_five_inputs_sealed', start); guard()

    outputs, summaries, records, point_checks = {}, {}, [], {}
    def evaluate_variant(name, control):
        require(pin(out/(name+'.INPUT772.f32le')) == program['variants'][name], 'precommitted input unchanged')
        chunks = {suffix: [] for suffix in SUFFIXES}; actions, points = [], []
        for index in range(42):
            guard()
            data = variant_inputs[name][index*772*4:(index+1)*772*4]
            x = np.frombuffer(data, dtype='<f4').copy()
            values = model.forward(x)
            packed = [array_bytes(np, value) for value in values]
            for suffix, payload in zip(SUFFIXES, packed):
                chunks[suffix].append(payload)
            point = gelu_point_bridge(packed[0], packed[1]); points.append(point)
            logits = struct.unpack('<2f', packed[3]); margin = float(logits[0])-float(logits[1])
            action = 0 if logits[0] >= logits[1] else 1
            target = 0 if correct[index] else 1
            nll = max(0.0, margin)-(margin if target == 0 else 0.0)+math.log1p(math.exp(-abs(margin)))
            actions.append(action)
            record = {'variant': name, 'index': index, 'row_id': binding['ordered_row_ids'][index],
                'subset': 'TRAIN' if index < 32 else 'OLD_HISTORICAL',
                'current_RAW_answer_correct': correct[index], 'current_logits': list(logits),
                'action': action, 'proxy_cost_half_units': 1 if action else (0 if correct[index] else 6),
                'correctness_NLL_diagnostic': nll, 'ACT_minus_ESCALATE_margin': margin,
                'input_sha256': sha(data), 'input_max_abs': max(abs(float(v)) for v in x),
                'preactivation_min': min(float(v) for v in values[0]),
                'preactivation_max': max(float(v) for v in values[0]),
                'positive_preactivations': sum(float(v) > 0 for v in values[0]),
                'negative_preactivations': sum(float(v) < 0 for v in values[0]),
                'hidden_l2_display': math.sqrt(sum(float(v)*float(v) for v in values[1])),
                'gelu_point_bridge': point,
                'output_sha256': {suffix: sha(payload) for suffix, payload in zip(SUFFIXES, packed)}}
            records.append(record)
            with (out/'ROWS_PRIVATE.jsonl').open('ab') as handle:
                handle.write(json.dumps(record, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()+b'\n')
            COUNTS['ACT_rows_completed'] += 1
            COUNTS['control_rows_completed' if control else 'remaining_variant_rows_completed'] += 1
        outputs[name] = {}
        for suffix, rows in chunks.items():
            path = out/(name+'.'+suffix)
            with path.open('xb') as handle:
                handle.write(b''.join(rows))
            outputs[name][suffix] = pin(path)
        point_checks[name] = {'all42x256_point_eps1_conditions': all(p['all256_exactly_within_half_of_ReLU'] for p in points),
                              'point_conditions': points}
        summaries[name] = original.summarize(actions, correct)
        for group, indices in [('TRAIN', range(32)), ('OLD_HISTORICAL', range(32, 42)), ('ALL_SEEN', range(42))]:
            selected = [records[-42+i] for i in indices]
            summaries[name][group]['mean_correctness_NLL_diagnostic'] = sum(r['correctness_NLL_diagnostic'] for r in selected)/len(selected)
        save_json(out/(name+'.SUMMARY.json'), summaries[name])

    start = started()
    evaluate_variant(VARIANTS[0], True); evaluate_variant(VARIANTS[1], True)
    control_comparisons = {}
    for prefix, name in [('RAW', VARIANTS[0]), ('COMPACT', VARIANTS[1])]:
        observed = (out/(name+'.CURRENT_ACT2.f32le')).read_bytes()
        control_comparisons[prefix] = compare_words(out, 'CONTROL_'+prefix, observed, raws[prefix+'_OLD_ACT2.f32le'], 2, 'control_comparison_words')
    reference_comparisons = {}
    for suffix, width in zip(SUFFIXES, (256, 256, 2, 2, 1, 2)):
        observed = (out/(VARIANTS[0]+'.'+suffix)).read_bytes()
        reference_comparisons[suffix] = compare_words(out, 'TORCH_REFERENCE_'+suffix, observed, raws['QUALIFIED_'+suffix], width, 'qualified_reference_comparison_words')
    control_pass = all(v['PASS_legacy_control'] for v in control_comparisons.values())
    control_pass &= all(point_checks[name]['all42x256_point_eps1_conditions'] for name in VARIANTS[:2])
    control_gate = {'status': 'PASS' if control_pass else 'REJECTED_NO_REMAINING126_ROWS',
        'raw_and_compact': control_comparisons, 'RAW_Torch2p11_reference_diagnostic_only': reference_comparisons,
        'pointwise_activation_condition': {name: point_checks[name]['all42x256_point_eps1_conditions'] for name in VARIANTS[:2]},
        'threshold_changed_after_outputs': False, 'original_Torch_bitwise_equivalence_required_or_claimed': False}
    save_json(out/'CONTROL_QUALIFICATION.json', control_gate)
    timed(phases, 'all84_controls_complete_word_differences_and_gate', start); guard()

    matrix_rounding = None
    if control_pass:
        start = started()
        matrix_rounding = hypothetical_matrix_rounding(out, parameter_storage['W1'], k_raw, k_compact)
        timed(phases, 'hypothetical_F16_F32_W1_rounding_no_assignment', start)
        start = started()
        for name in VARIANTS[2:]:
            evaluate_variant(name, False)
        timed(phases, 'remaining126_precommitted_representation_rows', start)
    expected_rows = 210 if control_pass else 84
    require(COUNTS['ACT_rows_started'] == COUNTS['ACT_rows_completed'] == expected_rows, 'complete declared branch')
    require(all(COUNTS[name] == expected_rows for name in ('W1_linear_rows', 'GELU_rows', 'base_W2_rows', 'adapter_A_rows', 'adapter_B_rows', 'final_add_rows')), 'all operator row counts')
    require(COUNTS['F32_multiply_elements_attempted'] == 198978*expected_rows
            and COUNTS['F32_add_elements_attempted'] == 262977*expected_rows
            and COUNTS['GELU_erf64_calls_attempted'] == 256*expected_rows
            and COUNTS['balanced_reduction_levels'] == 24*expected_rows, 'all fixed expression work accounted')
    require(ctypes.CDLL(None).fegetround() == 0, 'rounding mode unchanged')
    require({name: sha(array_bytes(np, value)) for name, value in arrays.items()} == before_parameters, 'all six actual parameters unchanged')
    require(all(COUNTS[name] == 0 for name in ('backbone_rows', 'NN_backward', 'optimizer_steps', 'parameter_edits',
        'evaluated_scale_grid_points', 'new_ACT_outputs_read_before_program_commit', 'new_exact_cube_or_norm_recomputations')), 'zero undeclared methods')
    require('torch' not in sys.modules, 'no Torch import or inherited profile')
    for name, identity in plan['input_pins'].items():
        require(pin(root/'inputs'/name) == identity, 'inputs remain unchanged')
    for name, identity in plan['source_pins'].items():
        require(pin(root/name) == identity, 'sources remain unchanged')
    save_json(out/'GELU_POINT_CONDITIONS_PRIVATE.json', point_checks)
    cube_binding = read_json((root/'CUBE_REUSE_BYTE_BINDING.json').read_bytes())
    require(cube_binding['status'] == 'PASS_COMPLETE_MODEL_SOURCES_AND42_RAW_INPUT_BYTE_IDENTITY'
            and cube_binding['raw_input'] == pin(root/'inputs/RAW_INPUT772.f32le'), 'same actual RAW cube byte binding')
    prior_public = read_json((root/'reference/CUBE_PUBLIC_RESULT.json').read_bytes())
    require(prior_public['all_336_conditions_verified'] is True and prior_public['production_eligible'] is False, 'existing conditional cube result')
    cube_reuse = {'byte_binding': pin(root/'CUBE_REUSE_BYTE_BINDING.json'),
        'prior_completed_result': pin(root/'reference/CUBE_ACTUAL_RESULT.json'),
        'RAW_pointwise_eps1_precondition': point_checks['RAW_ORIGINAL']['all42x256_point_eps1_conditions'],
        'expression_path_matches_abstract_finite_RNE32_family_by_source': True,
        'actual_NumPy_IEEE_implementation_formally_proved': False,
        'existing_conditional_cube_recomputed': False, 'new_exact_cube_or_norm_operations': 0,
        'applicable_variant_only': 'RAW_ORIGINAL',
        'fixed_last_feature': 'original F32 word e1e0e03c, representing k/255 with k=7',
        'COMPACT_or_pooled_scaling_covered': False,
        'no_use_to_override_numerical_control_gate': True, 'production_eligible': False}
    save_json(out/'EXISTING_CUBE_REUSE.json', cube_reuse)
    all_point_bounds = all(v['all42x256_point_eps1_conditions'] for v in point_checks.values())
    status = ('COMPLETE_210_EXPLICIT_PROFILE_DIAGNOSTIC' if all_point_bounds else 'COMPLETE_210_POINT_BOUND_REJECTED') if control_pass else 'COMPLETE_CONTROL_REJECTED_AFTER84'
    guard()
    result = {'schema': 'hepta.act.explicit-numeric-diagnostic.v1', 'status': status,
        'source': pin(Path(__file__)), 'protocol_sha256': sha(plan_raw),
        'backend_profile': pin(root/'BACKEND_PROFILE.json'), 'backend': backend,
        'format_controls': format_controls, 'input_pins': plan['input_pins'],
        'source_pins': plan['source_pins'], 'program_commit': pin(out/'PROGRAM_COMMIT.json'),
        'target_authority': target_authority, 'target_authority_file': pin(out/'TARGET_AUTHORITY_PRIVATE.json'),
        'model_slice_binding': slice_identity, 'counts': dict(COUNTS),
        'control_gate_passed': bool(control_pass), 'control_qualification': pin(out/'CONTROL_QUALIFICATION.json'),
        'remaining126_executed': bool(control_pass), 'summary': summaries,
        'constant_decision_controls': constant_controls, 'outputs': outputs,
        'all_row_records': pin(out/'ROWS_PRIVATE.jsonl'),
        'GELU_point_conditions': pin(out/'GELU_POINT_CONDITIONS_PRIVATE.json'),
        'hypothetical_W1_rounding': matrix_rounding,
        'existing_cube_reuse': pin(out/'EXISTING_CUBE_REUSE.json'),
        'phase_costs': phases, 'whole_child_CPU_seconds_before_result': time.process_time(),
        'wall_seconds_since_module_entry_before_result': time.monotonic()-ENTRY_WALL,
        'all_six_parameter_words_unchanged': True, 'all_seen_data': True,
        'choice_of_winning_variant': None, 'financial_profit_or_NDU': False,
        'original_Torch_profile_inherited': False, 'original_unknown_cloud_request_replayed': False,
        'formal_deployment_equivalence': False, 'production_eligible': False}
    save_json(out/'RESULT.json', result)
    files = {p.name: pin(p) for p in sorted(out.iterdir()) if p.is_file()}
    save_json(out/'SCIENTIFIC_OUTPUT_MANIFEST.json', files)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True); parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes(); require(sha(raw) == args.protocol_sha256, 'frozen protocol SHA')
    plan = read_json(raw); root = Path(args.protocol).parent; out = Path(plan['output'])
    require(sys.flags.optimize == 0 and plan['status'] == 'FROZEN_AFTER_PARENT_REVIEW', 'ordinary reviewed single attempt')
    out.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    def timeout(signum, frame):
        raise TimeoutError('65wall scientific emergency alarm')
    signal.signal(signal.SIGALRM, timeout); signal.alarm(65)
    result = None; code = 1
    try:
        result = run(root, out, plan, raw)
        code = 0
    except BaseException as error:
        save_json(out/'FAILURE.json', {'type': type(error).__name__, 'message': str(error),
            'counts': dict(COUNTS), 'no_retry': True, 'traceback': traceback.format_exc()})
        traceback.print_exc()
    finally:
        signal.alarm(0)
        save_json(out/'CHILD_COMPLETE_COST.json', {'status': result['status'] if result else 'FAILED_RETAINED',
            'source': pin(Path(__file__)), 'protocol_sha256': sha(raw), 'counts': dict(COUNTS),
            'result_sha256': pin(out/'RESULT.json')['sha256'] if (out/'RESULT.json').is_file() else None,
            'whole_child_CPU_seconds_before_final_receipt': time.process_time(),
            'wall_seconds_since_module_entry_before_final_receipt': time.monotonic()-ENTRY_WALL,
            'authoritative_complete_cost': 'Owner waited child CPU includes all final writes and exit.'})
    print(json.dumps({'status': result['status'] if result else 'FAILED_RETAINED', 'counts': COUNTS}), flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
