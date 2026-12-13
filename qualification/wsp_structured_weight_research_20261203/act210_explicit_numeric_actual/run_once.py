"""Portable source-audited single waited child; no procfs/subreaper claim."""
import time
ENTRY_WALL = time.monotonic()
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import subprocess
import sys
import zipfile


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pin(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b''):
            digest.update(chunk)
    return {'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def finite(v):
    return type(v) in (int, float) and math.isfinite(v) and v >= 0


def load(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True); parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes(); need(hashlib.sha256(raw).hexdigest() == args.protocol_sha256, 'frozen protocol SHA')
    p = json.loads(raw); root = Path(args.protocol).parent
    need(sys.flags.optimize == 0 and p['status'] == 'FROZEN_AFTER_PARENT_REVIEW', 'ordinary reviewed owner')
    need(p['budgets'] == {'child_CPU_seconds': 30, 'child_wall_seconds': 60,
        'owner_combined_CPU_seconds': 40, 'owner_wall_seconds': 90,
        'child_RLIMIT_CPU_soft': 30, 'child_RLIMIT_CPU_hard': 31,
        'child_emergency_wall_alarm': 65, 'cleanup_wall_seconds': 5}, 'fixed budget')
    need(p['owner_contract'] == 'PINNED_SOURCE_AUDITED_SINGLE_WAITED_CHILD_NOT_ARBITRARY_DESCENDANT_CONTAINMENT', 'honest owner scope')
    for name, expected in p['source_pins'].items():
        need(pin(root/name) == expected, 'source identity:'+name)
    need(pin(Path(__file__)) == p['source_pins']['run_once.py'], 'this owner identity')
    science = Path(p['output']); output = Path(p['owner_output'])
    need(not science.exists(), 'one attempt scientific output must not exist')
    output.mkdir(parents=True, exist_ok=False)
    before = resource.getrusage(resource.RUSAGE_CHILDREN); child = None; launch_started = None
    receipt = {'schema': 'hepta.act.explicit-numeric-single-child-owner.v1',
        'source': p['source_pins']['diagnose.py'], 'protocol_sha256': args.protocol_sha256,
        'child_creation_attempts': 0, 'confirmed_child_launches': 0,
        'automatic_retries': 0, 'procfs_enumeration_used': False,
        'arbitrary_descendant_runtime_completeness_proved': False,
        'owner_contract': p['owner_contract'], 'production_eligible': False}
    try:
        env = dict(os.environ)
        for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[key] = '1'
        for key in ('CUDA_VISIBLE_DEVICES', 'HIP_VISIBLE_DEVICES', 'ROCR_VISIBLE_DEVICES'):
            env[key] = ''
        env['PYTHONDONTWRITEBYTECODE'] = '1'; env['PYTHONHASHSEED'] = '0'
        need(90-(time.monotonic()-ENTRY_WALL) > 0, 'owner admission wall budget')
        with (output/'STDOUT.raw').open('xb') as stdout, (output/'STDERR.raw').open('xb') as stderr:
            receipt['child_creation_attempts'] = 1
            launch_started = time.monotonic()
            child = subprocess.Popen([sys.executable, '-B', str(root/'diagnose.py'),
                '--protocol', args.protocol, '--protocol-sha256', args.protocol_sha256],
                cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                start_new_session=True)
            receipt['confirmed_child_launches'] = 1
            child.wait(timeout=max(.001, min(60.0, 90-(time.monotonic()-ENTRY_WALL))))
    except BaseException as error:
        receipt['execution_error'] = {'type': type(error).__name__, 'message': str(error)}
    finally:
        if child is not None and child.poll() is None:
            try:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait(timeout=5)
            except BaseException as error:
                receipt['owned_group_cleanup_error'] = {'type': type(error).__name__, 'message': str(error)}
    child_launch_to_reap_wall = (time.monotonic()-launch_started
        if launch_started is not None and child is not None and child.poll() is not None else None)
    checks = {}
    try:
        result = load(science/'RESULT.json'); cost = load(science/'CHILD_COMPLETE_COST.json')
        status = result.get('status'); passed = result.get('control_gate_passed')
        need(type(passed) is bool, 'explicit control gate Boolean')
        expected_rows = 210 if passed else 84; expected_variants = p['variants'] if passed else p['variants'][:2]
        checks['complete_branch_status'] = (status in ('COMPLETE_210_EXPLICIT_PROFILE_DIAGNOSTIC', 'COMPLETE_210_POINT_BOUND_REJECTED') if passed else status == 'COMPLETE_CONTROL_REJECTED_AFTER84')
        checks['source_protocol_cost_binding'] = (result.get('source') == cost.get('source') == p['source_pins']['diagnose.py']
            and result.get('protocol_sha256') == cost.get('protocol_sha256') == args.protocol_sha256
            and cost.get('result_sha256') == pin(science/'RESULT.json')['sha256']
            and cost.get('status') == status and cost.get('counts') == result.get('counts'))
        work = result.get('counts', {})
        checks['complete_operator_counts'] = all(work.get(k) == expected_rows for k in ('ACT_rows_started', 'ACT_rows_completed',
            'W1_linear_rows', 'GELU_rows', 'base_W2_rows', 'adapter_A_rows', 'adapter_B_rows', 'final_add_rows'))
        checks['staged_population'] = (work.get('control_rows_completed') == 84
            and work.get('remaining_variant_rows_completed') == (126 if passed else 0)
            and result.get('remaining126_executed') is passed and sorted(result.get('outputs', {})) == sorted(expected_variants))
        checks['full_expression_work'] = (work.get('F32_multiply_elements_attempted') == 198978*expected_rows
            and work.get('F32_add_elements_attempted') == 262977*expected_rows
            and work.get('F32_multiply_array_calls') == 7*expected_rows
            and work.get('F32_add_array_calls') == 28*expected_rows
            and work.get('balanced_reduction_levels') == 24*expected_rows
            and work.get('GELU_erf64_calls_attempted') == 256*expected_rows
            and work.get('GELU_point_bridge_words_checked') == 256*expected_rows
            and work.get('finite_intermediate_array_checks') == 36*expected_rows)
        checks['all_controls_and_inputs_committed'] = (work.get('control_comparison_words') == 168
            and work.get('qualified_reference_comparison_words') == 21798
            and work.get('scale_formula_calls') == 2 and work.get('variant_input_rows_sealed') == 210
            and work.get('decision_constant_baseline_rows') == 84)
        checks['zero_undeclared_methods'] = all(work.get(k) == 0 for k in ('backbone_rows', 'NN_backward', 'optimizer_steps',
            'parameter_edits', 'evaluated_scale_grid_points', 'new_ACT_outputs_read_before_program_commit',
            'new_exact_cube_or_norm_recomputations'))
        checks['finite_child_cost'] = (all(finite(cost.get(k)) for k in ('whole_child_CPU_seconds_before_final_receipt',
            'wall_seconds_since_module_entry_before_final_receipt'))
            and all(finite(result.get(k)) for k in ('whole_child_CPU_seconds_before_result',
                'wall_seconds_since_module_entry_before_result'))
            and bool(result.get('phase_costs')) and all(isinstance(v,dict)
                and set(v) == {'CPU_seconds','wall_seconds'} and all(finite(n) for n in v.values())
                for v in result['phase_costs'].values()))
        checks['scope'] = (result.get('all_six_parameter_words_unchanged') is True
            and all(result.get(k) is False for k in ('financial_profit_or_NDU', 'original_Torch_profile_inherited',
                'original_unknown_cloud_request_replayed', 'formal_deployment_equivalence', 'production_eligible'))
            and result.get('choice_of_winning_variant') is None)
        manifest = load(science/'SCIENTIFIC_OUTPUT_MANIFEST.json')
        existing = {q.name for q in science.iterdir() if q.is_file()}
        checks['all_output_files_listed'] = (existing == set(manifest) | {'SCIENTIFIC_OUTPUT_MANIFEST.json', 'CHILD_COMPLETE_COST.json'}
            and len(existing) == (76 if passed else 54))
        checks['all_output_file_hashes'] = all(Path(name).name == name and not (science/name).is_symlink()
            and pin(science/name) == identity for name, identity in manifest.items())
        roles = [('Z256.f32le',256), ('H256.f32le',256), ('BASE_ACT2.f32le',2),
                 ('CURRENT_ACT2.f32le',2), ('INNER1.f32le',1), ('OUTER2.f32le',2)]
        arrays = {}
        for name in expected_variants:
            need(set(result['outputs'][name]) == {suffix for suffix,_ in roles}, 'all six output roles')
            for suffix,width in roles:
                path = science/(name+'.'+suffix)
                need(result['outputs'][name][suffix] == pin(path) and path.stat().st_size == 42*width*4, 'complete output matrix binding')
                arrays[(name,suffix)] = path.read_bytes()
        checks['all_array_roles_and_lengths'] = True
        checks['result_and_cost_manifests_bound'] = manifest.get('RESULT.json') == pin(science/'RESULT.json')
        for key in ('program_commit', 'target_authority_file', 'control_qualification', 'all_row_records',
                    'GELU_point_conditions', 'existing_cube_reuse'):
            name = {'program_commit': 'PROGRAM_COMMIT.json', 'target_authority_file': 'TARGET_AUTHORITY_PRIVATE.json',
                'control_qualification': 'CONTROL_QUALIFICATION.json', 'all_row_records': 'ROWS_PRIVATE.jsonl',
                'GELU_point_conditions': 'GELU_POINT_CONDITIONS_PRIVATE.json', 'existing_cube_reuse': 'EXISTING_CUBE_REUSE.json'}[key]
            need(result.get(key) == pin(science/name), 'named result artifact binding:'+key)
        program = load(science/'PROGRAM_COMMIT.json')
        checks['sealed_program_before_outputs'] = (program.get('new_head_outputs_read_before_commit') == 0
            and program.get('protocol_sha256') == args.protocol_sha256 and program.get('source') == p['source_pins']['diagnose.py']
            and list(program.get('variants', {})) == sorted(p['variants'])
            and program.get('profile_sha256') == p['source_pins']['BACKEND_PROFILE.json']['sha256']
            and program.get('target_authority') == result.get('target_authority'))
        # JSON canonicalization sorts object keys; ordered scientific variants are
        # bound separately in the protocol and row-stream order below.
        checks['all_committed_input_matrices'] = all(pin(science/(name+'.INPUT772.f32le')) == identity for name, identity in program['variants'].items())
        targets = load(science/'TARGET_AUTHORITY_PRIVATE.json')
        checks['target_byte_binding'] = (len(targets.get('correctness', [])) == 42
            and all(type(v) is bool for v in targets['correctness'])
            and hashlib.sha256(bytes(targets['correctness'])).hexdigest() == targets.get('correctness_bits_sha256')
            and {k:v for k,v in targets.items() if k != 'correctness'} == result.get('target_authority'))
        rows = [json.loads(line) for line in (science/'ROWS_PRIVATE.jsonl').read_bytes().splitlines() if line]
        checks['all_rows_fixed_order'] = (len(rows) == expected_rows and [(r.get('variant'),r.get('index')) for r in rows]
            == [(name,index) for name in expected_variants for index in range(42)])
        inputs = {name:(science/(name+'.INPUT772.f32le')).read_bytes() for name in expected_variants}
        for record in rows:
            name,index = record['variant'],record['index']
            need(record['input_sha256'] == hashlib.sha256(inputs[name][index*772*4:(index+1)*772*4]).hexdigest(), 'complete per-row input byte binding')
            need(record['current_RAW_answer_correct'] is targets['correctness'][index], 'per-row frozen RAW target')
            for suffix,width in roles:
                segment = arrays[(name,suffix)][index*width*4:(index+1)*width*4]
                need(record['output_sha256'][suffix] == hashlib.sha256(segment).hexdigest(), 'complete per-row output byte binding')
            logits = struct.unpack('<2f', arrays[(name,'CURRENT_ACT2.f32le')][index*8:(index+1)*8])
            need(list(logits) == record['current_logits'] and all(math.isfinite(v) for v in logits), 'stored final logits readback')
            action = 0 if logits[0] >= logits[1] else 1
            need(record['action'] == action and record['proxy_cost_half_units'] == (1 if action else (0 if targets['correctness'][index] else 6)), 'stored decision and proxy-cost readback')
        checks['all_row_byte_actions_and_costs_bound'] = True
        gate = load(science/'CONTROL_QUALIFICATION.json')
        gate_truth = all(v.get('PASS_legacy_control') is True for v in gate['raw_and_compact'].values())
        gate_truth &= all(v is True for v in gate['pointwise_activation_condition'].values())
        checks['strict_control_branch'] = (gate_truth is passed
            and gate.get('status') == ('PASS' if passed else 'REJECTED_NO_REMAINING126_ROWS')
            and set(gate['raw_and_compact']) == {'RAW','COMPACT'}
            and set(gate['pointwise_activation_condition']) == set(p['variants'][:2]))
        checks['constant_decision_controls_bound'] = (load(science/'CONSTANT_DECISION_CONTROLS.json') == result.get('constant_decision_controls')
            and set(result['constant_decision_controls']) == {'ALWAYS_ACT','ALWAYS_ESCALATE'})
        if passed:
            matrix_path = science/'HYPOTHETICAL_W1_ROUNDING_PRIVATE.json'
            need(result.get('hypothetical_W1_rounding') == pin(matrix_path), 'whole hypothetical matrix report SHA')
            matrix = load(matrix_path)
            need(set(matrix) == {'RAW','COMPACT'}, 'both fixed hypothetical gains')
            for label,item in matrix.items():
                gain = program['scale_certificates'][label]['k']
                need(item.get('gain_k') == gain and item.get('actual_parameter_assignments') == 0
                    and item.get('possible_effective_coordinates') == 256*768
                    and item.get('floating_graphwise_equivalence_claimed') is False, 'hypothetical domain and gain')
                for bits in (16,32):
                    fmt = item['F%d_hypothetical_W1' % bits]
                    need(fmt.get('format') == 'F%d' % bits and fmt.get('k') == gain
                        and fmt.get('coordinates') == 256*768
                        and fmt.get('independent_host_conversion_checks') == 256*768, 'complete hypothetical format audit')
            checks['matrix_rounding_branch'] = True
        else:
            checks['matrix_rounding_branch'] = (result.get('hypothetical_W1_rounding') is None
                and not (science/'HYPOTHETICAL_W1_ROUNDING_PRIVATE.json').exists())
        receipt.update(science_status=status, counts=work, control_gate_passed=passed,
            result=pin(science/'RESULT.json'), child_complete_cost=pin(science/'CHILD_COMPLETE_COST.json'))
    except BaseException as error:
        receipt['evidence_error'] = {'type': type(error).__name__, 'message': str(error)}
        checks['evidence_complete'] = False
    reaped = child is not None and child.poll() is not None
    checks['clean_direct_child_exit'] = (reaped and child.returncode == 0 and 'execution_error' not in receipt
        and 'owned_group_cleanup_error' not in receipt and not (science/'FAILURE.json').exists())
    try:
        checks['all_sources_still_bound'] = all(pin(root/name) == expected for name,expected in p['source_pins'].items())
        checks['all_inputs_still_bound'] = all(pin(root/'inputs'/name) == expected for name,expected in p['input_pins'].items())
        if reaped and science.exists():
            archive = output/'SCIENTIFIC_OUTPUTS_RETAINED.private.zip'
            with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for path in sorted(science.iterdir()):
                    need(path.is_file() and not path.is_symlink(), 'only owned regular scientific output files')
                    z.write(path,path.name)
            receipt['retained_output_archive'] = pin(archive)
            checks['retained_archive_size'] = archive.stat().st_size <= 64*1024*1024
        else:
            checks['retained_archive_size'] = False
    except BaseException as error:
        receipt['retention_error'] = {'type': type(error).__name__, 'message': str(error)}
        checks['output_retained'] = False
    # All substantive output verification, source/input hashes and archive work
    # precede this complete-cost snapshot. Only the small final receipt follows.
    after = resource.getrusage(resource.RUSAGE_CHILDREN); own = resource.getrusage(resource.RUSAGE_SELF)
    child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    owner_cpu = own.ru_utime+own.ru_stime; wall = time.monotonic()-ENTRY_WALL
    checks['complete_budget'] = (all(finite(v) for v in (child_cpu,owner_cpu,wall))
        and child_cpu <= 30 and child_cpu+owner_cpu <= 40 and wall <= 90
        and finite(child_launch_to_reap_wall) and child_launch_to_reap_wall <= 60)
    receipt.update(status='COMPLETE_WITHIN_BUDGET' if all(checks.values()) else 'FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED',
        checks=checks, complete_waited_child_CPU_seconds=child_cpu, full_owner_CPU_seconds=owner_cpu,
        combined_CPU_seconds=child_cpu+owner_cpu, wall_seconds_since_module_entry=wall,
        child_reaped=reaped, child_exit_code=child.returncode if child else None,
        direct_child_launch_to_reap_wall_seconds=child_launch_to_reap_wall,
        costs_partial_if_child_not_reaped=not reaped,
        cost_scope='Whole direct waited child plus all owner CPU and wall through archive/hash validation. Final small receipt serialization/readback/print/exit excluded. No asynchronous postchild watchdog;90wall is an acceptance gate. Only this Popen process group is cleaned, at most5wall; no procfs/subreaper/arbitrary-descendant claim.')
    final = (json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (output/'EXTERNAL_COST.json').open('xb') as handle:
        handle.write(final); handle.flush(); os.fsync(handle.fileno())
    need((output/'EXTERNAL_COST.json').read_bytes() == final, 'final owner receipt readback')
    print(final.decode(),end='',flush=True)
    return 0 if receipt['status'] == 'COMPLETE_WITHIN_BUDGET' else 1


if __name__ == '__main__':
    sys.exit(main())
