"""Stage A: one full and one bias tail fit; no new validation reads."""
import os
import time
ENTRY_WALL, ENTRY_CPU = time.perf_counter(), time.process_time()
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '2'

import argparse
import json
from pathlib import Path
import shutil
import traceback
import numpy as np
import scipy
from scipy.optimize import minimize
from runtime_support import (Ledger, array_identity, digest_file, runtime_info,
                             save_checkpoint, save_json, source_contract)
from tail_field import CachedTailField, load_inputs
from independent_checks import ScalarReference, prepare_legacy, run_checks


class FitBudgetStop(RuntimeError):
    pass


def fit_family(field, family, protocol, output, ledger):
    wall, cpu = time.perf_counter(), time.process_time()
    zero = np.zeros(field.shape, dtype=np.float64)
    state = {'calls': 0, 'completed_calls': 0, 'objective_invocations': 0, 'budget_refusals': 0, 'iterations': 0, 'last_x': zero.ravel().copy(), 'completed': False,
             'checkpoint_bytes': 0, 'checkpoint_wall': 0.0, 'checkpoint_cpu': 0.0}

    save_checkpoint(output / (family + '_INITIAL.npy'), zero)

    def refuse(reason):
        state['budget_refusals'] += 1
        ledger.emit({'event': 'objective_call_refused_without_evaluation', 'family': family,
                     'objective_invocation': state['objective_invocations'], 'reason': reason})
        raise FitBudgetStop(reason)

    def objective(flat):
        state['objective_invocations'] += 1
        if state['calls'] >= protocol['optimizer']['maxfun']:
            refuse('hard per-family 350-call budget exhausted')
        if time.perf_counter() - wall > protocol['family_soft_timeout_seconds']:
            refuse('registered per-family soft time budget exhausted')
        state['calls'] += 1
        value, gradient, diagnostic = field.value_gradient(flat, 'fit_' + family)
        state['last_x'] = np.asarray(flat, dtype=np.float64).copy()
        state['completed'] = True
        state['completed_calls'] += 1
        return value, gradient

    def callback(xk):
        start_wall, start_cpu = time.perf_counter(), time.process_time()
        path = output / (family + '_LAST_ACCEPTED.npy')
        save_checkpoint(path, np.asarray(xk).reshape(field.shape))
        state['iterations'] += 1
        state['checkpoint_bytes'] += path.stat().st_size
        state['checkpoint_wall'] += time.perf_counter() - start_wall
        state['checkpoint_cpu'] += time.process_time() - start_cpu
        ledger.emit({'event': 'accepted_iteration_checkpoint', 'family': family,
                     'iteration': state['iterations'], 'bytes': path.stat().st_size})

    try:
        result = minimize(objective, zero.ravel(), method='L-BFGS-B', jac=True,
                          callback=callback, options=protocol['optimizer'])
        candidate = np.asarray(result.x, dtype=np.float64).reshape(field.shape).copy()
        if not np.isfinite(candidate).all():
            raise ArithmeticError('optimizer returned nonfinite x')
        solver = {'returned_result': True, 'success': bool(result.success),
                  'status': int(result.status), 'message': str(result.message),
                  'nit': int(result.nit), 'nfev': int(result.nfev), 'njev': int(result.njev)}
        origin = 'optimizer_returned_x'
    except Exception as error:
        candidate = state['last_x'].reshape(field.shape).copy()
        solver = {'returned_result': False, 'success': False, 'exception': type(error).__name__,
                  'message': str(error), 'traceback': traceback.format_exc()}
        origin = 'last_completed_fit_call' if state['completed'] else 'registered_zero_no_completed_fit_call'
        ledger.emit({'event': 'fit_failed_without_retry', 'family': family, 'solver': solver,
                     'retained_candidate_origin': origin})
    save_checkpoint(output / (family + '_LAST_COMPLETED.npy'), state['last_x'].reshape(field.shape))
    meta = {'family': family, 'shape': list(field.shape), 'optimizer': solver,
            'raw_candidate_origin': origin, 'fit_calls_started': state['calls'],
            'fit_calls_completed': state['completed_calls'], 'objective_callback_invocations': state['objective_invocations'],
            'budget_refusals_without_evaluation': state['budget_refusals'],
            'iterations_checkpointed': state['iterations'], 'initialization': 'all zeros',
            'scientific_restarts': 0, 'wall_seconds': time.perf_counter() - wall,
            'cpu_seconds': time.process_time() - cpu,
            'checkpoint_bytes_written_during_iterations': state['checkpoint_bytes'],
            'checkpoint_wall_seconds_during_iterations': state['checkpoint_wall'],
            'checkpoint_cpu_seconds_during_iterations': state['checkpoint_cpu'],
            'initial_and_final_checkpoint_bytes': (output / (family + '_INITIAL.npy')).stat().st_size
            + (output / (family + '_LAST_COMPLETED.npy')).stat().st_size}
    save_json(output / (family + '_FIT_STATUS.json'), meta)
    return candidate, meta


def select_candidate(matrix, diagnostic, checks, origin):
    gates = {'implementation_checks': bool(checks['passed']),
             'actual_fit_candidate': origin != 'registered_zero_no_completed_fit_call',
             'original_objective_nonpositive': bool(diagnostic['original_objective'] <= 0.0),
             'protection_kl_at_most_0_02': bool(diagnostic['protection_kl'] <= 0.02),
             'formal_original_gap_at_most_0_001': bool(diagnostic['formal_original_gap'] <= 0.001),
             'l2_gradient_at_most_1e_6': bool(diagnostic['residual'] <= 1e-6)}
    qualified = all(gates.values())
    choose = qualified and diagnostic['original_objective'] < 0.0
    selected = matrix.copy() if choose else np.zeros_like(matrix)
    return selected, {'selected': 'candidate' if choose else 'parent',
                      'solver_qualified': qualified, 'primary_success': bool(choose),
                      'training_gates': gates, 'tie_rule': 'parent when original F equals zero',
                      'raw_candidate_identity': array_identity(matrix),
                      'selected_identity': array_identity(selected),
                      'raw_candidate_origin': origin, 'floating_point_diagnostic_only': True,
                      'optimizer_success_bit_is_reported_separately': True,
                      'parent_fallback_is_learning_success': False}


def main(args):
    output = Path(args.out).resolve()
    output.mkdir(parents=True, exist_ok=False)
    ledger = Ledger(output / 'CALLS.jsonl')
    try:
        common_wall, common_cpu = time.perf_counter(), time.process_time()
        root = Path(__file__).resolve().parent
        protocol = source_contract(root, args.protocol_sha256)
        if (protocol['tasks'], protocol['tail_tasks'], protocol['mu'], protocol['gamma'], protocol['eta']) != (32, 8, 0.1, 1.0, 0.01):
            raise ValueError('registered mathematical constants changed')
        if np.__version__ != protocol['environment']['numpy'] or scipy.__version__ != protocol['environment']['scipy']:
            raise RuntimeError('registered NumPy/SciPy version mismatch')
        runtime_before = runtime_info(2)
        snapshot = output / 'source'
        snapshot.mkdir()
        for name in [*protocol['source_sha256'], 'PROTOCOL.json']:
            shutil.copyfile(root / name, snapshot / name)
        data = load_inputs(args.inputs, protocol)
        save_json(output / 'SOURCE_MANIFEST.json', {
            'stage': 'A', 'frozen_source_commit': args.frozen_commit,
            'protocol_sha256': args.protocol_sha256, 'source_sha256': protocol['source_sha256'],
            'input_identities': protocol['inputs'], 'input_directory': args.inputs,
            'legacy_objective_provenance': protocol['legacy_objective_provenance'],
            'new_test_or_validation_reads': 0})
        fields = {'full': CachedTailField(data, protocol, ledger, columns=9)}
        fields['bias'] = CachedTailField(data, protocol, ledger, columns=1, shared=fields['full'])
        common_cost = {'wall_seconds': time.perf_counter() - common_wall,
                       'cpu_seconds': time.process_time() - common_cpu}
        candidates, fits = {}, {}
        for family in ('full', 'bias'):
            candidates[family], fits[family] = fit_family(fields[family], family, protocol, output, ledger)
        raw_wall, raw_cpu = time.perf_counter(), time.process_time()
        np.savez(output / 'RAW_CANDIDATES.npz', raw_candidate=candidates['full'], bias_raw=candidates['bias'])
        raw_cost = {'wall_seconds': time.perf_counter() - raw_wall,
                    'cpu_seconds': time.process_time() - raw_cpu,
                    'bytes': (output / 'RAW_CANDIDATES.npz').stat().st_size}
        check_wall, check_cpu = time.perf_counter(), time.process_time()
        reference = ScalarReference(data, protocol, ledger)
        legacy = prepare_legacy(data, protocol, ledger)
        checks, diagnostics, arrays, selections, selected = {}, {}, {}, {}, {}
        for family in ('full', 'bias'):
            check, gradients, points, directions = run_checks(
                protocol, fields[family], candidates[family], ledger, family, reference, legacy[family])
            checks[family], diagnostics[family] = check, points
            selected[family], selections[family] = select_candidate(
                candidates[family], points['candidate'], check, fits[family]['raw_candidate_origin'])
            for point, gradient in gradients.items():
                arrays[family + '_' + point + '_gradient'] = gradient
                arrays[family + '_' + point + '_q'] = np.array(points[point]['q'])
                arrays[family + '_' + point + '_d'] = np.array(points[point]['d'])
            for index, direction in enumerate(directions):
                arrays[family + '_direction_' + str(index)] = direction
        check_cost = {'wall_seconds': time.perf_counter() - check_wall,
                      'cpu_seconds': time.process_time() - check_cpu}
        runtime_after = runtime_info(2)
        save_json(output / 'SELECTION.json', {
            'stage': 'A', 'families': selections,
            'both_families_solver_qualified': all(s['solver_qualified'] for s in selections.values()),
            'primary_success': all(s['primary_success'] for s in selections.values()),
            'stage_b_feature_comparison_requires_both_qualified': True,
            'selection_uses_new_validation': False})
        artifact_wall, artifact_cpu = time.perf_counter(), time.process_time()
        np.savez_compressed(output / 'COEFFICIENTS.npz', raw_candidate=candidates['full'],
                            selected=selected['full'], bias_raw=candidates['bias'], bias_selected=selected['bias'])
        arrays['task_ids'] = fields['full'].task_ids
        arrays['task_counts'] = fields['full'].counts
        arrays['parent_task_ce'] = fields['full'].parent_task_ce
        np.savez_compressed(output / 'DIAGNOSTICS.npz', **arrays)
        identities = {name: {'bytes': (output / name).stat().st_size, 'sha256': digest_file(output / name)}
                      for name in ('COEFFICIENTS.npz', 'DIAGNOSTICS.npz', 'SELECTION.json', 'SOURCE_MANIFEST.json')}
        artifact_cost = {'wall_seconds': time.perf_counter() - artifact_wall,
                         'cpu_seconds': time.process_time() - artifact_cpu}
        result = {
            'stage': 'A', 'frozen_source_commit': args.frozen_commit, 'fits': fits,
            'candidate_and_zero_diagnostics': diagnostics, 'independent_checks': checks,
            'ledger': ledger.summary(),
            'costs': {'common_preparation': common_cost, 'raw_candidate_snapshot': raw_cost, 'postfit_checks': check_cost,
                      'artifact_write_and_hash': artifact_cost,
                      'main_body_wall_before_final_reports_seconds': time.perf_counter() - ENTRY_WALL,
                      'main_cpu_before_final_reports_seconds': time.process_time() - ENTRY_CPU},
            'input_task_ids': fields['full'].task_ids.tolist(),
            'input_task_counts': fields['full'].counts.tolist(),
            'unique_training_labels': int(np.unique(data['train']['y']).size),
            'bias_feature_train_values': np.unique(data['train']['phi'][:, 0]).tolist(),
            'bias_feature_protection_values': np.unique(data['protection']['phi'][:, 0]).tolist(),
            'runtime_before': runtime_before, 'runtime_after': runtime_after,
            'artifacts': identities, 'new_validation_or_test_reads': 0,
            'formal_gaps_are_interval_bounds': False}
        save_json(output / 'FIT_RESULT.json', result)
        valid = all(check['passed'] for check in checks.values())
        completion = {
            'stage': 'A', 'status': 'completed' if valid else 'completed_with_failed_checks',
            'source_commit': args.frozen_commit, 'protocol_sha256': args.protocol_sha256,
            'implementation_checks_passed': valid,
            'both_families_solver_qualified': all(s['solver_qualified'] for s in selections.values()),
            'primary_success': all(s['primary_success'] for s in selections.values()),
            'scientific_fit_attempts': {'full': 1, 'bias': 1}, 'automatic_retry': False,
            'COEFFICIENTS.npz': identities['COEFFICIENTS.npz'],
            'FIT_RESULT.json_sha256': digest_file(output / 'FIT_RESULT.json'),
            'SELECTION.json_sha256': identities['SELECTION.json']['sha256'],
            'SOURCE_MANIFEST.json_sha256': identities['SOURCE_MANIFEST.json']['sha256'],
            'stage_a_result_commit_required_before_any_stage_b_new_data_read': True,
            'new_validation_or_test_reads': 0}
        save_json(output / 'COMPLETION.json', completion)
        print(json.dumps(completion, sort_keys=True), flush=True)
        return 0 if valid else 2
    except Exception as error:
        available = locals().get('candidates', {})
        retained = all(key in available for key in ('full', 'bias'))
        if retained:
            np.savez_compressed(output / 'COEFFICIENTS.npz', raw_candidate=available['full'],
                                selected=np.zeros_like(available['full']), bias_raw=available['bias'],
                                bias_selected=np.zeros_like(available['bias']))
            save_json(output / 'SELECTION.json', {'stage': 'A', 'status': 'failed_stage_a',
                      'full_selected': 'parent', 'bias_selected': 'parent', 'primary_success': False,
                      'both_families_solver_qualified': False, 'raw_candidates_retained': True})
        save_json(output / 'COMPLETION.json', {'stage': 'A', 'status': 'failed',
                  'source_commit': args.frozen_commit, 'protocol_sha256': args.protocol_sha256,
                  'primary_success': False, 'both_families_solver_qualified': False,
                  'implementation_checks_passed': False, 'raw_candidates_retained': retained,
                  'automatic_retry': False, 'new_validation_or_test_reads': 0})
        save_json(output / 'FAILURE.json', {
            'error': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc(),
            'ledger': ledger.summary(), 'automatic_retry': False, 'new_validation_or_test_reads': 0})
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--frozen-commit', required=True)
    raise SystemExit(main(parser.parse_args()))
