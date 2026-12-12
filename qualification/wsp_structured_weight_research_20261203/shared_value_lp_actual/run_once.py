"""Own one reviewed 60CPU/90wall shared-value LP attempt; never retry."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

started = time.monotonic()
phase_start = time.process_time()


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def pinned_bytes(spec):
    assert type(spec) is dict and set(spec) == {'path', 'bytes', 'sha256'}
    data = Path(spec['path']).read_bytes()
    assert len(data) == spec['bytes'] and hashlib.sha256(data).hexdigest() == spec['sha256']
    return data


def stop_and_reap(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=5)


parser = argparse.ArgumentParser()
parser.add_argument('--protocol', required=True)
parser.add_argument('--protocol-sha256', required=True)
args = parser.parse_args()
raw = Path(args.protocol).read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.protocol_sha256
p = json.loads(raw)
assert p['review_status'] == 'APPROVED_FIXED_METHOD'
assert p['budget'] == {'cpu_seconds': 60, 'wall_seconds': 90}
for key in ('source', 'owner_source'):
    spec = p[key]
    content = Path(spec['path']).read_bytes()
    assert len(content) == spec['bytes'] and hashlib.sha256(content).hexdigest() == spec['sha256']
assert p['owner_source']['path'] == str(Path(__file__).absolute())
out = Path(p['owner_output'])
out.mkdir(parents=True, exist_ok=False)
child_out = Path(p['output'])
assert not child_out.exists()
env = dict(os.environ)
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    env[key] = '1'
before = resource.getrusage(resource.RUSAGE_CHILDREN)
process = None
expired = False
try:
    with (out/'STDOUT.raw').open('xb') as stdout, (out/'STDERR.raw').open('xb') as stderr:
        assert time.monotonic() - started < 90, 'owner prevalidation exhausted wall budget'
        process = subprocess.Popen(
            [sys.executable, p['source']['path'], '--protocol', args.protocol,
             '--protocol-sha256', args.protocol_sha256],
            env=env, cwd=out, start_new_session=True, stdout=stdout, stderr=stderr,
        )
        while process.poll() is None:
            remaining = 90 - (time.monotonic() - started)
            if remaining <= 0:
                expired = True
                stop_and_reap(process)
                break
            try:
                process.wait(timeout=min(1.0, remaining))
            except subprocess.TimeoutExpired:
                pass
finally:
    if process is not None and process.poll() is None:
        stop_and_reap(process)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    result = {}
    parse_error = None
    result_path = child_out/'RESULT.json'
    if result_path.exists():
        try:
            result = json.loads(result_path.read_bytes())
        except Exception as error:
            parse_error = type(error).__name__ + ': ' + str(error)
    cost_path = child_out/'COMPLETE_COST.json'
    cost_pin, cost_parse_error, child_cost = None, None, {}
    if cost_path.is_file():
        try:
            cost_raw = cost_path.read_bytes()
            child_cost = json.loads(cost_raw)
            assert isinstance(child_cost, dict)
            cost_pin = {'path': str(cost_path), 'bytes': len(cost_raw), 'sha256': hashlib.sha256(cost_raw).hexdigest()}
        except Exception as error:
            cost_parse_error = type(error).__name__ + ': ' + str(error)
    evidence_ok = False
    evidence_error = None
    evidence_files_checked = 0
    try:
        if result:
            pinned_bytes(result['system']['exact_recipe_file'])
            certificate = json.loads(pinned_bytes(result['exact_certificate']))
            proposal = json.loads(pinned_bytes(result['proposal']))
            bounds_raw = pinned_bytes(result['numeric_bound_pairs'])
            evidence_files_checked += 4
            assert proposal['numeric_bound_pairs'] == result['numeric_bound_pairs']
            assert proposal['status'] == result['solver_status'] and proposal['success'] == result['solver_success']
            assert certificate['strict_original_ball_goal_exclusion'] == result['strict_original_ball_goal_exclusion']
            n, m, nnz = result['variables_excluding_elastic'], result['original_rows'], result['numeric_nnz_including_elastic']
            assert len(bounds_raw) == 16*n and result['system']['numeric_shape_including_elastic'] == [m, n+1]
            expected_bytes = {'CSR_DATA.f64le': 8*nnz, 'CSR_INDICES.i32le': 4*nnz,
                              'CSR_INDPTR.i32le': 4*(m+1), 'B_UB.f64le': 8*m}
            assert set(result['system']['numeric_arrays']) == set(expected_bytes)
            for name, spec in result['system']['numeric_arrays'].items():
                assert len(pinned_bytes(spec)) == expected_bytes[name]
                evidence_files_checked += 1
            expected_shapes = {'primal': [n+1], 'inequality_residual': [m], 'inequality_marginals': [m],
                               'lower_marginals': [n+1], 'upper_marginals': [n+1]}
            assert set(proposal['arrays']) <= set(expected_shapes)
            for name, array in proposal['arrays'].items():
                assert array['shape'] == expected_shapes[name]
                assert len(pinned_bytes(array['file'])) == 8*expected_shapes[name][0]
                evidence_files_checked += 1
            if 'lambda' in certificate:
                pinned_bytes(certificate['lambda'])
                evidence_files_checked += 1
            evidence_ok = True
    except Exception as error:
        evidence_error = type(error).__name__ + ': ' + str(error)
    failure = (child_out/'FAILURE.json').exists()
    phase_cpu = time.process_time() - phase_start
    usage = resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu = usage.ru_utime + usage.ru_stime
    wall = time.monotonic() - started
    identities = result.get('protocol_sha256') == args.protocol_sha256 and result.get('source') == p['source']
    cost_fields = ('whole_child_CPU_seconds_so_far', 'phase_CPU_seconds', 'phase_wall_seconds', 'maxrss_KiB')
    cost_bindings = (child_cost.get('source') == p['source'] and child_cost.get('protocol_sha256') == args.protocol_sha256
                     and child_cost.get('work') == result.get('work')
                     and all(finite_nonnegative(child_cost.get(key)) for key in cost_fields)
                     and all(finite_nonnegative(result.get('phase_cost_before_final_write', {}).get(key)) for key in cost_fields))
    external_cost_finite = all(finite_nonnegative(x) for x in (child_cpu, owner_cpu, phase_cpu, wall))
    complete = (process is not None and process.returncode == 0 and not expired and not failure and
                parse_error is None and cost_pin is not None and cost_parse_error is None and identities and
                result.get('status') == 'COMPLETE_ONE_LP_EXACT_SUPPORT_ANALYSIS' and evidence_ok and cost_bindings and external_cost_finite and
                result.get('work', {}).get('LP_calls') == 1 and child_cpu + owner_cpu <= 60 and wall <= 90)
    receipt = {'status': 'COMPLETE_WITHIN_BUDGET' if complete else 'FAILED_OR_INCOMPLETE_NO_RETRY',
               'source': p['source'], 'protocol_sha256': args.protocol_sha256,
               'exit_code': process.returncode if process else None, 'external_timeout': expired,
               'child_reaped': process is not None and process.poll() is not None,
               'failure_file_exists': failure, 'result_status': result.get('status'), 'parse_error': parse_error,
               'child_complete_cost': cost_pin, 'complete_cost_parse_error': cost_parse_error,
               'result_protocol_and_source_match': identities,
               'complete_evidence_files_present_and_match': evidence_ok, 'evidence_parse_error': evidence_error,
               'evidence_files_checked': evidence_files_checked, 'child_cost_source_protocol_work_and_finite_fields_match': cost_bindings,
               'external_cost_fields_finite_nonnegative': external_cost_finite,
               'waited_child_CPU_seconds': child_cpu, 'owner_CPU_seconds': owner_cpu,
               'owner_phase_CPU_seconds': phase_cpu, 'owner_pre_phase_CPU_seconds': owner_cpu-phase_cpu,
               'combined_CPU_seconds': child_cpu+owner_cpu, 'wall_seconds': wall,
               'child_maxrss_KiB': after.ru_maxrss, 'no_automatic_restart': True,
               'cost_scope': 'whole waited child plus full owner RUSAGE_SELF through final pre-receipt measurement; wall starts after owner imports and includes prevalidation; subsequent receipt assembly/write and owner exit excluded',
               'failure_does_not_invalidate_individually_checkable_math_but_is_not_a_complete_success': True}
    if result_path.exists():
        data = result_path.read_bytes()
        receipt['child_result'] = {'path': str(result_path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    with (out/'EXTERNAL_COST.json').open('x') as stream:
        json.dump(receipt, stream, sort_keys=True, separators=(',', ':'))
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(receipt, sort_keys=True), flush=True)
sys.exit(0 if complete else 1)
