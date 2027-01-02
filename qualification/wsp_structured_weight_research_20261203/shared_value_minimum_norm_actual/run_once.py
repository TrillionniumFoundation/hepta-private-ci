"""One source-audited direct-child QP proposal; complete60CPU/90wall gate."""
import time
started = time.monotonic()
import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys

phase_start = time.process_time()


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


need(sys.flags.optimize == 0, 'optimized Python is not admitted')


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def pinned_bytes(spec):
    assert type(spec) is dict and set(spec) == {'path', 'bytes', 'sha256'}
    raw = Path(spec['path']).read_bytes()
    assert len(raw) == spec['bytes'] and hashlib.sha256(raw).hexdigest() == spec['sha256']
    return raw


def stop_and_reap(process):
    record = {'attempted': True, 'scope': 'only the successful Popen process group and direct child',
              'kill_error': None, 'wait_error': None}
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except BaseException as error:
        record['kill_error'] = {'type': type(error).__name__, 'message': str(error)}
    try:
        process.wait(timeout=5)
    except BaseException as error:
        record['wait_error'] = {'type': type(error).__name__, 'message': str(error)}
    record['direct_child_reaped'] = process.returncode is not None
    return record


def verify_artifacts(result, p, child_out, protocol_sha):
    artifacts = result['artifacts']
    assert type(artifacts) is dict
    for spec in artifacts.values():
        assert Path(spec['path']).parent == child_out
        pinned_bytes(spec)
    trajectory = json.loads(pinned_bytes(result['numeric_trajectory']))
    assert result['numeric_trajectory'] == artifacts['TRAJECTORY']
    k = trajectory['iterations']
    assert type(k) is int and 1 <= k <= 8192 and k == result['numeric_iterations']
    expected_steps = [v for v in (0, 256, 1024, 4096, 8192) if v <= k]
    if k not in expected_steps:
        expected_steps.append(k)
    assert [v['iteration'] for v in trajectory['trace']] == expected_steps
    assert trajectory['terminal'] == trajectory['trace'][-1]
    assert trajectory['max_iterations'] == 8192 and trajectory['fixed_phase_CPU_limit'] == 20
    assert trajectory['fixed_phase_wall_limit'] == 30 and trajectory['only_terminal_dual_is_exactly_checked'] is True
    assert finite_nonnegative(trajectory['phase_CPU_seconds']) and finite_nonnegative(trajectory['phase_wall_seconds'])
    expected_status = 'FIXED_8192_UPDATES_COMPLETE' if k == 8192 else 'FIXED_NUMERIC_PHASE_LIMIT_LAST_COMPLETE_ITERATE'
    assert trajectory['status'] == result['numeric_phase_status'] == expected_status
    if k < 8192:
        assert trajectory['phase_CPU_seconds'] >= 20 or trajectory['phase_wall_seconds'] >= 30
    expected_sizes = {'A_DATA': 723758*8, 'A_INDICES': 723758*4, 'A_INDPTR': 24892*4, 'RHS': 24891*8,
        'ROW_POWER': 24891*4, 'COLUMN_POWER': 8634*4, 'SIGMA': 24891*8, 'TAU': 8634*8,
        'NUMERIC_BOUNDS': 8634*2*8}
    for name, size in expected_sizes.items():
        assert artifacts[name]['bytes'] == size
    prefix_keys = set()
    for row in trajectory['trace']:
        prefix = 'ITER_%05d' % row['iteration']
        assert row['primal'] == artifacts[prefix+'_PRIMAL'] and row['dual_normalized'] == artifacts[prefix+'_DUAL']
        assert row['primal']['bytes'] == 8634*8 and row['dual_normalized']['bytes'] == 24891*8
        assert json.loads(pinned_bytes(artifacts[prefix+'_TRACE'])) == row
        assert row['not_a_feasibility_or_optimality_certificate'] is True
        assert all(finite_nonnegative(row[key]) for key in ('numeric_objective', 'numeric_max_original_row_violation',
            'numeric_max_auxiliary_box_violation', 'phase_CPU_seconds', 'phase_wall_seconds'))
        prefix_keys.update((prefix+'_PRIMAL', prefix+'_DUAL', prefix+'_TRACE'))
    base_keys = set(expected_sizes) | {'CLAIM', 'MATRIX_AND_STEPS_BINDING', 'TRAJECTORY', 'USED_LAMBDA',
        'POINT_ROWS', 'POINT_BOXES', 'POINT_SELECTORS', 'POINT_PRODUCTS', 'POINT_FRACTIONAL_BELLMAN',
        'EXACT_CERTIFICATE', 'TERMINAL_DIAGNOSTIC'}
    assert len(base_keys) == 20 and set(artifacts) == base_keys | prefix_keys
    claim = json.loads(pinned_bytes(artifacts['CLAIM']))
    assert claim['source'] == p['source'] and claim['protocol_sha256'] == protocol_sha
    assert claim['initial_point'] == p['B_primal'] and claim['one_bounded_numeric_QP_trajectory_and_one_terminal_direction_check'] is True
    matrix = json.loads(pinned_bytes(artifacts['MATRIX_AND_STEPS_BINDING']))
    assert matrix['source'] == p['source'] and matrix['protocol_sha256'] == protocol_sha
    assert matrix['original_rows'] == 24891 and matrix['nonelastic_variables'] == 8634 and matrix['nonelastic_nnz'] == 723758
    assert matrix['original_elastic_column_removed_and_nothing_else_changed'] is True
    assert matrix['complete_original_exact_recipe'] == p['B_exact_recipes']
    assert set(matrix['matrix_and_step_files']) == set(expected_sizes) | {'CLAIM'}
    assert all(spec == artifacts[name] for name, spec in matrix['matrix_and_step_files'].items())
    step = matrix['exact_preconditioner_proof']
    assert step['strict_operator_bound_less_than_one'] is True and step['no_floating_convergence_or_optimality_claim'] is True
    assert step['rho'] == {'numerator_hex': 'f', 'denominator_hex': '10'}
    assert step['squared_operator_norm_upper'] == {'numerator_hex': 'e1', 'denominator_hex': '100'}
    assert set(step['files']) == {'ROW_POWER', 'COLUMN_POWER', 'SIGMA', 'TAU'}
    assert all(spec == artifacts[name] for name, spec in step['files'].items())
    expected_gzip = {'POINT_ROWS': 24891, 'POINT_BOXES': 8634, 'POINT_SELECTORS': 2130,
                     'POINT_PRODUCTS': 1169, 'POINT_FRACTIONAL_BELLMAN': 2130}
    for name, count in expected_gzip.items():
        value = json.loads(gzip.decompress(pinned_bytes(artifacts[name])))
        assert set(value) == {'rows'} and len(value['rows']) == count
    used = json.loads(gzip.decompress(pinned_bytes(artifacts['USED_LAMBDA'])))
    assert set(used) == {'original_scale_nonnegative_lambda'} and len(used['original_scale_nonnegative_lambda']) == 24891
    assert result['exact_certificate'] == artifacts['EXACT_CERTIFICATE']
    certificate = json.loads(pinned_bytes(artifacts['EXACT_CERTIFICATE']))
    assert len(certificate['g']) == 147 and len(certificate['h']) == 8487
    assert certificate['used_lambda'] == artifacts['USED_LAMBDA']
    assert certificate['exact_auxiliary_support_dimensions'] == 8487
    assert certificate['only_one_terminal_multiplier_direction'] is True
    assert certificate['no_larger_neural_ball_extrapolation'] is True
    assert certificate['strict_original_ball_goal_exclusion'] is result['strict_original_ball_goal_exclusion']
    assert result['certificate_aggregates'] == {key: value for key, value in certificate.items() if key not in ('g', 'h', 'used_lambda')}
    diagnostic = json.loads(pinned_bytes(artifacts['TERMINAL_DIAGNOSTIC']))
    assert result['terminal_diagnostic'] == artifacts['TERMINAL_DIAGNOSTIC']
    assert result['terminal_diagnostic_aggregates'] == diagnostic
    assert diagnostic['numeric_objective_minus_dual_is_not_reported_as_a_gap_when_primal_infeasible'] is True
    assert diagnostic['even_exact_relaxation_feasibility_would_not_certify_a_neural_model'] is True
    expected_work = {'one_saved_primal_vector_read': 1, 'original_numeric_coefficient_words_bound': 723758,
        'original_linear_rows_bound': 24891, 'constant_original_rows_verified': 12780,
        'exact_preconditioner_coefficient_words': 723758, 'numeric_QP_trajectories': 1,
        'numeric_QP_updates': k, 'optimizer_sparse_matvecs': 2*k, 'diagnostic_sparse_matvecs': len(expected_steps),
        'quadratic_objective_prox_evaluations': k, 'auxiliary_box_projections': k, 'dual_nonnegative_projections': k,
        'exact_terminal_original_rows_checked': 24891, 'terminal_exact_row_coefficient_products': 723758,
        'terminal_exact_variable_boxes_checked': 8634, 'constant_eliminated_products_checked': 3713,
        'selector_words_diagnosed': 4882, 'selector_sum_equations_checked': 2130,
        'true_nonconstant_product_residuals_checked': 1169, 'fractional_Bellman_residual_decompositions_checked': 2130,
        'exact_certificate_direction_checks': 1, 'exact_auxiliary_support_dimensions': 8487,
        'LP_calls': 0, 'external_QP_solver_calls': 0, 'new_model_forwards': 0, 'new_RN_replays': 0,
        'new_hidden_forwards': 0, 'new_policy_DP': 0, 'new_upper_DP': 0, 'new_materialized_checkpoints': 0,
        'neural_backward': 0, 'neural_optimizer_steps': 0, 'new_worlds': 0, 'new_branch_nodes': 0}
    assert all(result['work'].get(key) == value for key, value in expected_work.items())
    assert result['no_gradient_free_optimizer_claim'] is True
    assert result['same_fractional_selector_and_McCormick_relaxations_retained'] is True
    assert result['numeric_objective_or_convergence_never_substitutes_for_exact_certificate'] is True
    return {'artifacts_verified': len(artifacts), 'iterations': k, 'checkpoint_iterations': expected_steps,
            'all_predeclared_work_counts_match': True, 'not_an_independent_mathematical_recheck': True}


parser = argparse.ArgumentParser()
parser.add_argument('--protocol', required=True)
parser.add_argument('--protocol-sha256', required=True)
args = parser.parse_args()
raw = Path(args.protocol).read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.protocol_sha256
p = json.loads(raw)
assert p['review_status'] == 'APPROVED_FIXED_METHOD' and p['budget'] == {'cpu_seconds': 60, 'wall_seconds': 90}
for key in ('source', 'owner_source'):
    pinned_bytes(p[key])
need(p['process_accounting_profile'] == 'SOURCE_AUDITED_FIXED_SINGLE_CHILD_PORTABLE', 'one explicit process scope')
for spec in p['source_audited_program_files']:
    pinned_bytes(spec)
assert p['owner_source']['path'] == str(Path(__file__).absolute())
out, child_out = Path(p['owner_output']), Path(p['output'])
out.mkdir(parents=True, exist_ok=False)
assert not child_out.exists()
env = dict(os.environ)
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    env[key] = '1'
before = resource.getrusage(resource.RUSAGE_CHILDREN)
process, expired = None, False
owner_exception = None
cleanup = {'attempted': False, 'scope': 'only the successful Popen process group and direct child',
           'kill_error': None, 'wait_error': None, 'direct_child_reaped': False}
try:
    with (out/'STDOUT.raw').open('xb') as stdout, (out/'STDERR.raw').open('xb') as stderr:
        assert time.monotonic()-started < 90, 'owner prevalidation wall exhausted'
        process = subprocess.Popen([sys.executable, p['source']['path'], '--protocol', args.protocol,
                                    '--protocol-sha256', args.protocol_sha256],
                                   cwd=out, env=env, start_new_session=True, stdout=stdout, stderr=stderr)
        while process.poll() is None:
            remaining = 90-(time.monotonic()-started)
            if remaining <= 0:
                expired = True
                break
            try:
                process.wait(timeout=min(1.0, remaining))
            except subprocess.TimeoutExpired:
                pass
except BaseException as error:
    owner_exception = {'type': type(error).__name__, 'message': str(error)}
finally:
    try:
        if process is not None and process.poll() is None:
            cleanup = stop_and_reap(process)
        elif process is not None:
            cleanup['direct_child_reaped'] = True
    except BaseException as error:
        cleanup['unexpected_cleanup_error'] = {'type': type(error).__name__, 'message': str(error)}
        cleanup['direct_child_reaped'] = False
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    result, child_cost = {}, {}
    errors, pins = {}, {}
    for name, target in [('RESULT.json', result), ('COMPLETE_COST.json', child_cost)]:
        try:
            path = child_out/name
            data = path.read_bytes()
            parsed = json.loads(data)
            assert type(parsed) is dict
            target.update(parsed)
            pins[name] = {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        except BaseException as error:
            errors[name] = {'type': type(error).__name__, 'message': str(error)}
    evidence, evidence_error = None, None
    try:
        evidence = verify_artifacts(result, p, child_out, args.protocol_sha256)
    except BaseException as error:
        evidence_error = {'type': type(error).__name__, 'message': str(error)}
    fields = ('whole_child_CPU_seconds_so_far', 'phase_CPU_seconds', 'phase_wall_seconds', 'maxrss_KiB')
    identities = (result.get('source') == p['source'] == child_cost.get('source') and
        result.get('protocol_sha256') == args.protocol_sha256 == child_cost.get('protocol_sha256') and
        result.get('work') == child_cost.get('work') and result.get('B_result') == p['B_result'] and
        result.get('initial_point') == p['B_primal'])
    finite_costs = (all(finite_nonnegative(child_cost.get(key)) for key in fields) and
        all(finite_nonnegative(result.get('phase_cost_before_final_write', {}).get(key)) for key in fields))
    failure = (child_out/'FAILURE.json').exists()
    phase_cpu = time.process_time()-phase_start
    usage = resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu = usage.ru_utime+usage.ru_stime
    wall = time.monotonic()-started
    complete = (owner_exception is None and cleanup['kill_error'] is None and cleanup['wait_error'] is None and
        cleanup['direct_child_reaped'] and process is not None and process.returncode == 0 and not expired and
        not failure and not errors and evidence is not None and evidence_error is None and identities and finite_costs and
        result.get('status') == 'COMPLETE_FIXED_MINIMUM_NORM_QP_PROPOSAL_AND_EXACT_CHECK' and
        all(finite_nonnegative(value) for value in (child_cpu, owner_cpu, phase_cpu, wall)) and
        child_cpu+owner_cpu <= 60 and wall <= 90)
    receipt = {'status': 'COMPLETE_WITHIN_BUDGET' if complete else 'FAILED_OR_INCOMPLETE_NO_RETRY',
        'source': p['source'], 'protocol_sha256': args.protocol_sha256,
        'child_result': pins.get('RESULT.json'), 'child_complete_cost': pins.get('COMPLETE_COST.json'),
        'source_protocol_work_initial_point_bindings_match': identities, 'finite_nonnegative_child_cost_fields': finite_costs,
        'complete_evidence_verification': evidence, 'evidence_error': evidence_error, 'parse_errors': errors,
        'failure_file_exists': failure, 'external_timeout': expired, 'exit_code': process.returncode if process else None,
        'child_reaped': process is not None and process.returncode is not None,
        'owner_exception': owner_exception, 'cleanup': cleanup,
        'process_accounting_profile': p['process_accounting_profile'], 'optimized_python_refused_by_nonassert_guard': True,
        'unknown_descendant_family_runtime_verification': False, 'procfs_or_subreaper_used': False,
        'initial_or_unrelated_children_enumerated_or_signaled': False,
        'source_audited_program_files': p['source_audited_program_files'],
        'unreaped_direct_child_means_partial_cost_and_never_PASS': not cleanup['direct_child_reaped'],
        'waited_child_CPU_seconds': child_cpu, 'owner_CPU_seconds': owner_cpu, 'owner_phase_CPU_seconds': phase_cpu,
        'combined_CPU_seconds': child_cpu+owner_cpu, 'wall_seconds': wall, 'child_maxrss_KiB': after.ru_maxrss,
        'no_automatic_restart': True, 'mathematical_optimizer_work_is_not_neural_training': True,
        'cost_scope': 'Complete waited fixed single child plus full owner RUSAGE_SELF through final pre-receipt snapshot, including cleanup, all declared artifact byte hashes, gzip extents and trace/certificate/point bindings. Not runtime proof of unknown descendants. Wall begins after first time import and includes all subsequent imports and prevalidation. Final small receipt assembly/write/print/exit excluded; failure cleanup does not extend60CPU/90wall acceptance.'}
    try:
        with (out/'EXTERNAL_COST.json').open('x') as stream:
            json.dump(receipt, stream, sort_keys=True, separators=(',', ':'), allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    except BaseException as error:
        complete = False
        record = {'status': 'OWNER_FINAL_RECEIPT_WRITE_OR_PRINT_FAILED', 'type': type(error).__name__,
                  'message': str(error), 'receipt_representation': repr(receipt), 'no_retry': True}
        try:
            with (out/'RECEIPT_WRITE_FAILURE.json').open('x') as stream:
                json.dump(record, stream, sort_keys=True, allow_nan=False)
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as second:
            record['failure_artifact_error'] = {'type': type(second).__name__, 'message': str(second)}
        sys.stderr.write(json.dumps(record, sort_keys=True, allow_nan=False)+'\n')
        sys.stderr.flush()
sys.exit(0 if complete else 1)
