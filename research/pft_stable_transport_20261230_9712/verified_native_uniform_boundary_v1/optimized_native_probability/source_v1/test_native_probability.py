"""Synthetic binding and CLI qualification; no real input or candidate arrays."""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
import numpy as np

SOURCE = Path(__file__).parent
spec = importlib.util.spec_from_file_location('optimized_probability_runner', SOURCE / 'native_probability_audit.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
FIELD_NAMES = ['base_w1', 'base_b1', 'a1', 'b1', 'base_w3', 'base_b3', 'a3', 'b3', 'base_ln_weight', 'base_ln_bias']
BOOL_KEYS = ['all_native_structural_gates_passed', 'all_native_observation_gates_passed', 'baseline_all_bitwise_equal',
             'original_parameter_buffers_unchanged', 'all_ten_applied_fields_match_expected',
             'nonselected_body_and_head_words_unchanged', 'captured_h1_bitwise_unchanged', 'complete_final_field_roster_archived',
             'fields_archived_from_actual_parameter_tensors', 'source_bindings_verified_before_execution',
             'source_bindings_verified_after_execution', 'input_bindings_verified_after_execution']
ZERO_KEYS = ['encoder_forwards', 'production_writes', 'f64_reference_forwards', 'new_candidates_constructed']
COUNTS = {phase + suffix: 6 for phase in ['baseline', 'candidate']
          for suffix in ['_scorer_forwards_started', '_scorer_forwards_returned', '_groups_verified']}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(path):
    b = path.read_bytes()
    return {'name': path.name, 'bytes': len(b), 'sha256': sha(b)}


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n')
    return record(path)


def fixture(root, variant):
    files = root / 'inputs'
    files.mkdir()
    output = root / 'output'
    output.mkdir()
    targets = np.arange(6, dtype='<i8')
    logits = np.zeros((6, 7), dtype='<f4')
    logits[np.arange(6), targets] = 4.25
    if variant == 'partial_exp_cap':
        logits[2, targets[2]] = 65
    if variant == 'partial_argmax_tie':
        logits[2, (targets[2] + 1) % 7] = logits[2, targets[2]]
    paths = {role: files / name for role, name in {
        'native_arrays': 'SYNTHETIC_NATIVE_ARRAYS.npz', 'original_input': 'SYNTHETIC_INPUT.npz',
        'native_result': 'SYNTHETIC_NATIVE.json', 'native_operator': 'SYNTHETIC_OPERATOR.json',
        'native_parameter_manifest': 'SYNTHETIC_FIELDS.json', 'native_protocol': 'SYNTHETIC_NATIVE_PROTOCOL.json'}.items()}
    np.savez_compressed(paths['native_arrays'], candidate_logits=logits)
    np.savez_compressed(paths['original_input'], target_slots=targets)
    expected_fields = {name: {'dtype': 'float32', 'shape': [1], 'sha256': sha(np.array([i], dtype='<f4').tobytes())}
                       for i, name in enumerate(FIELD_NAMES)}
    fields = {'schema': 'hepta.optimized_native.actual_parameter_buffers.v1', 'candidate_sha256': 'b' * 64,
              'complete_final_roster': True, 'complete_original_roster': True, 'new_candidate_materializations': 0,
              'original_arrays': copy.deepcopy(expected_fields), 'final_arrays': copy.deepcopy(expected_fields)}
    if variant == 'field_hash_mismatch':
        fields['final_arrays']['base_w1']['sha256'] = '0' * 64
    write_json(paths['native_parameter_manifest'], fields)
    source_identity = {'runner': {'name': 'synthetic_native.py', 'bytes': 1, 'sha256': 'c' * 64}}
    native_protocol = {'schema': 'hepta.optimized_native.protocol.v1', 'parent_id': 'a' * 64,
        'files': {'candidate': {'sha256': 'b' * 64}}, 'source_files': copy.deepcopy(source_identity),
        'calls': {'baseline_scorer_forwards': 6, 'candidate_scorer_forwards': 6}, 'encoder_forwards': 0, 'new_candidates': 0}
    if variant == 'native_protocol_candidate':
        native_protocol['files']['candidate']['sha256'] = 'd' * 64
    if variant == 'native_protocol_source':
        native_protocol['source_files']['runner']['sha256'] = 'd' * 64
    native_protocol_spec = write_json(paths['native_protocol'], native_protocol)
    binding = {'schema': 'hepta.optimized_native.result.v1', 'status': 'replayed', 'parent_id': 'a' * 64,
        'input_sha256': record(paths['original_input'])['sha256'], 'candidate_sha256': 'b' * 64,
        'native_logits_sha256': sha(logits.tobytes()), 'protocol_identity': native_protocol_spec,
        'scientific_retry': False, 'calls': {'baseline_scorer_forwards': 6, 'candidate_scorer_forwards': 6}}
    binding.update({k: True for k in BOOL_KEYS})
    binding.update({k: 0 for k in ZERO_KEYS})
    final_archive = {'name': 'SYNTHETIC_FINAL_PARAMETERS.npz', 'bytes': 1, 'sha256': 'e' * 64}
    native = dict(copy.deepcopy(binding), trace={'status': 'completed', 'work': dict(COUNTS)},
                  source_files=source_identity, artifacts=[record(paths['native_arrays']), final_archive])
    if variant == 'native_field_gate':
        native['all_ten_applied_fields_match_expected'] = False
    if variant == 'native_gate_wrong_type':
        native['baseline_all_bitwise_equal'] = 1
    if variant == 'native_count_mismatch':
        native['trace']['work']['candidate_scorer_forwards_returned'] = 5
    if variant == 'array_archive_binding':
        native['artifacts'][0]['sha256'] = 'f' * 64
    native_spec = write_json(paths['native_result'], native)
    operator = {'schema': 'hepta.optimized_native.operator.v1', 'returncode': 0, 'timed_out': False,
                'scientific_retry': False, 'entry_unchanged_after_execution': True, 'entry_sha256': 'c' * 64,
                'artifacts': [record(paths['native_arrays']), final_archive, native_spec, record(paths['native_parameter_manifest'])]}
    if variant == 'operator_failed':
        operator['returncode'] = 1
    if variant == 'operator_artifact_binding':
        operator['artifacts'][2]['sha256'] = '0' * 64
    write_json(paths['native_operator'], operator)
    protocol = {'schema': 'hepta.optimized_native_probability.protocol.v1', 'method': audit.METHOD,
        'array_key': 'candidate_logits', 'target_key': 'target_slots', 'scientific_forwards': 0, 'weight_writes': 0,
        'scope': 'real_softmax_of_exactly_promoted_sealed_native_F32_logits',
        'bound_files': {k: record(v) for k, v in paths.items()},
        'source_files': {role: record(SOURCE / name) for role, name in {
            'core': 'native_probability_core.py', 'runner': 'native_probability_audit.py',
            'operator': 'native_probability_operator.py', 'controls': 'test_native_probability.py'}.items()},
        'native_parent_binding': binding, 'native_count_binding': COUNTS,
        'expected_field_bindings': {'original_arrays': expected_fields, 'final_arrays': expected_fields},
        'final_parameter_archive': final_archive, 'native_logits_array_sha256': sha(logits.tobytes()),
        'target_slots_array_sha256': sha(targets.tobytes())}
    if variant == 'protocol_missing_fields':
        protocol['expected_field_bindings'].pop('original_arrays')
    if variant == 'input_digest':
        protocol['bound_files']['original_input']['sha256'] = '0' * 64
    if variant == 'target_digest':
        protocol['target_slots_array_sha256'] = '0' * 64
    protocol_path = root / 'SYNTHETIC_PROTOCOL.json'
    protocol_spec = write_json(protocol_path, protocol)
    return {'out_dir': str(output), 'protocol_path': str(protocol_path), 'protocol_identity': protocol_spec,
            'inputs': {k: str(v) for k, v in paths.items()}}


def check(result, returncode, variant):
    work = result['trace']['work']
    assert result['scientific_forwards'] == result['weight_writes'] == result['model_parameter_arrays_loaded'] == 0
    if variant == 'success':
        assert returncode == 0 and result['status'] == 'passed' and result['all_groups_passed']
        assert work['array_loads_completed'] == 2 and work['exp_completed'] == 36
        assert work['logits_promoted_completed'] == 42 and work['groups_completed'] == 6
        assert result['source_bindings_verified_before_execution'] and result['source_bindings_verified_after_execution']
    else:
        assert returncode == 1 and result['status'] == 'failed'
        if variant in ['partial_exp_cap', 'partial_argmax_tie']:
            assert work['array_loads_completed'] == 2 and work['groups_completed'] == 2
            assert work['exp_completed'] == (12 if variant == 'partial_exp_cap' else 14)
        elif variant == 'target_digest':
            assert work['array_loads_completed'] == 2 and work['exp_attempted'] == 0
        else:
            assert work.get('array_loads_attempted', 0) == 0 and work.get('exp_attempted', 0) == 0


def main():
    q = json.load(sys.stdin)
    out = Path(q['out_dir'])
    begin = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    variants = ['success', 'native_field_gate', 'native_gate_wrong_type', 'native_count_mismatch',
                'operator_failed', 'operator_artifact_binding', 'field_hash_mismatch', 'native_protocol_candidate',
                'native_protocol_source', 'protocol_missing_fields', 'array_archive_binding', 'input_digest',
                'target_digest', 'partial_exp_cap', 'partial_argmax_tie']
    rows = []
    modes = [('API', variants), ('CLI', ['success', 'input_digest'])]
    if q.get('repair_only') is True:
        modes = [('API', ['partial_argmax_tie'])]
    for mode, choices in modes:
        for variant in choices:
            row = {'mode': mode, 'variant': variant, 'passed': False}
            try:
                with tempfile.TemporaryDirectory(dir=out, prefix='synthetic-') as temp:
                    request = fixture(Path(temp), variant)
                    output = Path(request['out_dir'])
                    if mode == 'API':
                        with contextlib.redirect_stdout(io.StringIO()):
                            code = audit.execute(request)
                    else:
                        output.rmdir()
                        entry = SOURCE / 'native_probability_audit.py'
                        opq = {'mode': 'audit', 'request_id': 'synthetic-optimized-probability-' + variant,
                               'entry': str(entry), 'entry_sha256': record(entry)['sha256'], 'out_dir': str(output), 'child_request': request}
                        completed = subprocess.run([sys.executable, '-I', '-B', str(SOURCE / 'native_probability_operator.py')],
                            input=json.dumps(opq).encode(), capture_output=True, timeout=45, check=False)
                        code = completed.returncode
                        op = json.loads((output / 'OPERATOR_RECEIPT.json').read_text())
                        assert code == op['returncode'] and not op['timed_out'] and op['entry_unchanged_after_execution']
                        assert (output / 'operator.stderr').read_bytes() == b''
                        row['operator'] = op
                    result = json.loads((output / audit.OUTPUTS['public']).read_text())
                    row.update(returncode=code, trace=result['trace'], result_status=result['status'])
                    check(result, code, variant)
                    row['passed'] = True
            except Exception as error:
                row.update(error_type=type(error).__name__, error=str(error))
            rows.append(row)
    after = resource.getrusage(resource.RUSAGE_SELF)
    result = {'schema': 'hepta.optimized_native_probability.binding_controls.v1', 'cases': rows,
              'passed': sum(x['passed'] for x in rows), 'total': len(rows), 'all_passed': all(x['passed'] for x in rows),
              'real_data_NPZ_reads': 0, 'real_data_audit_executions': 0, 'scientific_forwards': 0, 'weight_writes': 0,
              'math_core_controls_reused': 31, 'math_core_controls_rerun': 0,
              'source_identities': [record(x) for x in sorted(SOURCE.glob('*.py'))],
              'cost': {'wall_seconds_after_imports': time.perf_counter() - begin, 'cpu_user_self_seconds': after.ru_utime - before.ru_utime,
                       'cpu_system_self_seconds': after.ru_stime - before.ru_stime, 'peak_rss_self_kib': after.ru_maxrss},
              'nested_costs_do_not_sum': True}
    target = out / 'BINDING_CONTROLS.json'
    with target.open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({'passed': result['passed'], 'total': result['total'], 'all_passed': result['all_passed']}))
    return 0 if result['all_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
