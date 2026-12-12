"""One complete 30CPU/45wall exact audit of a retained primal; no retry."""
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


# Mandatory even when -O was supplied. Every remaining assert is therefore
# active in the only admitted interpreter invocation.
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


parser = argparse.ArgumentParser()
parser.add_argument('--protocol', required=True)
parser.add_argument('--protocol-sha256', required=True)
args = parser.parse_args()
raw = Path(args.protocol).read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.protocol_sha256
p = json.loads(raw)
assert p['review_status'] == 'APPROVED_FIXED_METHOD' and p['budget'] == {'cpu_seconds': 30, 'wall_seconds': 45}
for key in ('source', 'owner_source'):
    pinned_bytes(p[key])
need(p['process_accounting_profile'] == 'SOURCE_AUDITED_FIXED_SINGLE_CHILD_PORTABLE', 'one explicit process accounting scope')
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
        assert time.monotonic()-started < 45, 'owner prevalidation wall exhausted'
        process = subprocess.Popen([sys.executable, p['source']['path'], '--protocol', args.protocol,
                                    '--protocol-sha256', args.protocol_sha256],
                                   cwd=out, env=env, start_new_session=True, stdout=stdout, stderr=stderr)
        while process.poll() is None:
            remaining = 45-(time.monotonic()-started)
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
    errors = {}
    pins = {}
    for name, target in [('RESULT.json', result), ('COMPLETE_COST.json', child_cost)]:
        path = child_out/name
        try:
            data = path.read_bytes()
            parsed = json.loads(data)
            assert type(parsed) is dict
            target.update(parsed)
            pins[name] = {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        except Exception as error:
            errors[name] = {'type': type(error).__name__, 'message': str(error)}
    evidence_ok, evidence_error = False, None
    try:
        expected = {'boxes': 8634, 'selectors': 2130, 'products': 1169,
                    'fractional_Bellman': 2130, 'all_original_rows': 24891}
        assert set(result['private_evidence']) == set(expected)
        for name, count in expected.items():
            saved = json.loads(gzip.decompress(pinned_bytes(result['private_evidence'][name])))
            assert set(saved) == {'rows'} and len(saved['rows']) == count
        evidence_ok = True
    except Exception as error:
        evidence_error = {'type': type(error).__name__, 'message': str(error)}
    cost_fields = ('whole_child_CPU_seconds_so_far', 'phase_CPU_seconds', 'phase_wall_seconds', 'maxrss_KiB')
    identities = (result.get('source') == p['source'] == child_cost.get('source') and
                  result.get('protocol_sha256') == args.protocol_sha256 == child_cost.get('protocol_sha256') and
                  result.get('work') == child_cost.get('work') and result.get('B_result') == p['B_result'] and
                  result.get('point') == p['B_primal'])
    finite_costs = (all(finite_nonnegative(child_cost.get(k)) for k in cost_fields) and
                    all(finite_nonnegative(result.get('phase_cost_before_final_write', {}).get(k)) for k in cost_fields))
    expected_work = {'one_saved_primal_vector_read': 1, 'all_original_variable_boxes_checked': 8634,
                     'original_delta_norm_squared_checks': 1, 'selector_words_diagnosed': 4882,
                     'selector_sum_equations_checked': 2130, 'true_nonconstant_product_residuals_checked': 1169,
                     'constant_eliminated_products_checked': 3713,
                     'fractional_Bellman_residual_decompositions_checked': 2130,
                     'original_exact_row_residuals_checked': 24891, 'original_row_nonzero_products_evaluated': 723758,
                     'constant_original_rows_verified_not_readded': 12780,
                     'LP_calls': 0, 'new_model_forwards': 0, 'new_RN_replays': 0, 'new_hidden_forwards': 0,
                     'new_policy_DP': 0, 'new_upper_DP': 0, 'new_parameter_candidates': 0,
                     'neural_backward': 0, 'neural_optimizer_steps': 0, 'new_worlds': 0, 'new_branch_nodes': 0}
    counts_ok = all(result.get('work', {}).get(k) == v for k, v in expected_work.items())
    failure = (child_out/'FAILURE.json').exists()
    phase_cpu = time.process_time()-phase_start
    usage = resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu = usage.ru_utime+usage.ru_stime
    wall = time.monotonic()-started
    complete = (owner_exception is None and cleanup['kill_error'] is None and cleanup['wait_error'] is None and
                cleanup['direct_child_reaped'] and process is not None and process.returncode == 0 and not expired and not failure and not errors and
                result.get('status') == 'COMPLETE_EXACT_STORED_PRIMAL_DIAGNOSTIC_NO_MODEL_CLAIM' and
                identities and finite_costs and counts_ok and evidence_ok and
                all(finite_nonnegative(x) for x in (child_cpu, owner_cpu, phase_cpu, wall)) and
                child_cpu+owner_cpu <= 30 and wall <= 45)
    receipt = {'status': 'COMPLETE_WITHIN_BUDGET' if complete else 'FAILED_OR_INCOMPLETE_NO_RETRY',
               'source': p['source'], 'protocol_sha256': args.protocol_sha256,
               'child_result': pins.get('RESULT.json'), 'child_complete_cost': pins.get('COMPLETE_COST.json'),
               'source_protocol_work_point_bindings_match': identities, 'all_predeclared_counts_match': counts_ok,
               'finite_nonnegative_child_cost_fields': finite_costs, 'all_private_evidence_hashes_and_extents_match': evidence_ok,
               'parse_errors': errors, 'evidence_error': evidence_error, 'failure_file_exists': failure,
               'external_timeout': expired, 'exit_code': process.returncode if process else None,
               'child_reaped': process is not None and process.returncode is not None,
               'owner_exception': owner_exception, 'cleanup': cleanup,
               'process_accounting_profile': p['process_accounting_profile'],
               'optimized_python_refused_by_nonassert_guard': True,
               'unknown_descendant_family_runtime_verification': False,
               'procfs_or_subreaper_used': False,
               'initial_or_unrelated_children_enumerated_or_signaled': False,
               'source_audited_program_files': p['source_audited_program_files'],
               'unreaped_direct_child_means_partial_cost_and_never_PASS': not cleanup['direct_child_reaped'],
               'waited_child_CPU_seconds': child_cpu, 'owner_CPU_seconds': owner_cpu,
               'owner_phase_CPU_seconds': phase_cpu, 'combined_CPU_seconds': child_cpu+owner_cpu,
               'wall_seconds': wall, 'child_maxrss_KiB': after.ru_maxrss, 'no_automatic_restart': True,
               'diagnostic_point_violations_never_trigger_repair_or_reoptimization': True,
               'cost_scope': 'Complete waited single child plus full owner RUSAGE_SELF through final pre-receipt snapshot, including cleanup and private evidence hashing/decompression/extent checks. This is the source-audited fixed single-child profile, not runtime proof about unknown descendants. Wall begins immediately after the first time import and includes following imports and prevalidation. Final small receipt assembly/write/print/exit excluded; failure cleanup does not extend30CPU/45wall acceptance.'}
    try:
        with (out/'EXTERNAL_COST.json').open('x') as stream:
            json.dump(receipt, stream, sort_keys=True, separators=(',', ':'), allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    except BaseException as error:
        complete = False
        failure_record = {'status': 'OWNER_FINAL_RECEIPT_WRITE_OR_PRINT_FAILED',
                          'type': type(error).__name__, 'message': str(error),
                          'receipt_representation': repr(receipt), 'no_retry': True}
        # A partial EXTERNAL_COST is never overwritten. Preserve both a separate
        # failure artifact and the caller's captured stderr whenever possible.
        try:
            with (out/'RECEIPT_WRITE_FAILURE.json').open('x') as stream:
                json.dump(failure_record, stream, sort_keys=True, allow_nan=False)
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as second:
            failure_record['failure_artifact_error'] = {'type': type(second).__name__, 'message': str(second)}
        sys.stderr.write(json.dumps(failure_record, sort_keys=True, allow_nan=False)+'\n')
        sys.stderr.flush()
sys.exit(0 if complete else 1)
