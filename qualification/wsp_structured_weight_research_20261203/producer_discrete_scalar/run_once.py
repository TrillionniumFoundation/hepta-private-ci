"""One audited fixed scalar program in one waited child; no procfs claims.

This owner does not certify arbitrary descendant containment. Its only launched
executable is the pinned source program, whose selected semantic functions do
not create processes. Cleanup only targets that Popen-created process group.
"""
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
import subprocess
import sys


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(spec):
    path = Path(spec['path'])
    need(pin(path) == spec, 'complete bound input')
    return path.read_bytes()


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    need(sys.flags.optimize == 0, 'ordinary interpreter; fixed source assertions stay enabled')
    raw = Path(args.protocol).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == args.protocol_sha256, 'frozen protocol')
    p = json.loads(raw)
    need(p['status'] == 'FROZEN_AFTER_STATIC_PEER' and p['budget'] == {'combined_CPU_seconds': 20, 'wall_seconds': 30}, 'fixed one-attempt budget')
    need(p['owner_contract'] == 'PINNED_SOURCE_AUDITED_SINGLE_WAITED_CHILD_NOT_ARBITRARY_DESCENDANT_CONTAINMENT', 'honest owner scope')
    need(read(p['owner_source']) == Path(__file__).read_bytes(), 'actual owner bytes')
    read(p['source'])
    out = Path(p['owner_output']); out.mkdir(parents=True, exist_ok=False)
    science = Path(p['output']); need(not science.exists(), 'new scientific output')
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    receipt = {'schema': 'hepta.producer.audited-single-child-owner.v2', 'source': p['source'], 'protocol_sha256': args.protocol_sha256,
        'child_launches': 0, 'automatic_retries': 0, 'procfs_enumeration_used': False,
        'arbitrary_descendant_runtime_completeness_proved': False,
        'owner_contract': p['owner_contract'], 'production_eligible': False}
    try:
        env = dict(os.environ)
        for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[key] = '1'
        need(30 - (time.monotonic() - ENTRY_WALL) > 0, 'owner prevalidation exhausted wall budget')
        with (out/'STDOUT.raw').open('xb') as stdout, (out/'STDERR.raw').open('xb') as stderr:
            receipt['child_launches'] = 1
            process = subprocess.Popen([sys.executable, p['source']['path'], '--protocol', args.protocol,
                '--protocol-sha256', args.protocol_sha256], env=env, cwd=out, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, start_new_session=True)
            process.wait(timeout=max(.001, 30 - (time.monotonic() - ENTRY_WALL)))
    except BaseException as error:
        receipt['exception'] = {'type': type(error).__name__, 'message': str(error)}
    finally:
        if process is not None and process.poll() is None:
            try:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=5)
            except BaseException as error:
                receipt['owned_group_cleanup_error'] = {'type': type(error).__name__, 'message': str(error)}
    checks = {}
    try:
        result = json.loads((science/'RESULT.json').read_bytes())
        cost = json.loads((science/'COMPLETE_COST.json').read_bytes())
        checks['source_protocol'] = (result.get('source') == cost.get('source') == p['source']
            and result.get('protocol_sha256') == cost.get('protocol_sha256') == args.protocol_sha256)
        checks['work_receipt'] = result.get('work') == cost.get('work')
        checks['complete_status'] = result.get('status') == 'COMPLETE_ALL_ORIGINAL_DISCRETE_SCALAR_PATHS_MATCH'
        work = result.get('work', {})
        checks['complete_worlds_states_words'] = (work.get('original_worlds') == 16 and work.get('state_keys_checked') == 8688
            and work.get('masks_checked') == 8688 and work.get('public_feature_F64_words_checked') == 373584)
        checks['zero_undeclared_compute'] = all(work.get(k) == 0 for k in ('new_neural_forwards', 'new_hidden_forwards',
            'new_RN_neural_replays', 'new_policy_DP', 'new_optimal_DP', 'new_Oracle_calls', 'new_mass_or_bank_calls', 'new_worlds', 'parameter_candidates'))
        checks['cost_fields_finite'] = all(finite(row.get(key)) for row in (cost, result.get('phase_cost_before_final_write', {}))
            for key in ('whole_child_CPU_seconds', 'wall_seconds_since_module_entry', 'maxrss_KiB'))
        checks['protected_scope'] = (result.get('production_eligible') is False
            and result.get('new_mass_bank_probability_or_posterior_producer_qualification') is False
            and result.get('new_model_hidden_Q_B_or_value_replay') is False
            and result.get('observation_branch_probability_values_recomputed') is False)
        receipt['result'] = pin(science/'RESULT.json'); receipt['child_complete_cost'] = pin(science/'COMPLETE_COST.json')
        receipt['work'] = work
    except Exception as error:
        receipt['evidence_error'] = {'type': type(error).__name__, 'message': str(error)}
        checks['evidence_complete'] = False
    checks['source_still_bound'] = pin(Path(p['source']['path'])) == p['source']
    reaped = process is not None and process.poll() is not None
    checks['clean_fixed_child_exit'] = (reaped and process.returncode == 0 and 'exception' not in receipt
        and 'owned_group_cleanup_error' not in receipt and not (science/'FAILURE.json').exists())
    after = resource.getrusage(resource.RUSAGE_CHILDREN); own = resource.getrusage(resource.RUSAGE_SELF)
    child_CPU = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    owner_CPU = own.ru_utime + own.ru_stime; wall = time.monotonic() - ENTRY_WALL
    checks['complete_budget'] = all(finite(v) for v in (child_CPU, owner_CPU, wall)) and child_CPU + owner_CPU <= 20 and wall <= 30
    receipt.update(status='COMPLETE_WITHIN_BUDGET' if all(checks.values()) else 'FAILED_INCOMPLETE_OR_OVER_BUDGET_NO_RETRY', checks=checks,
        waited_child_CPU_seconds=child_CPU, full_owner_CPU_seconds=owner_CPU, combined_CPU_seconds=child_CPU+owner_CPU, wall_seconds=wall,
        child_reaped=reaped, child_exit_code=process.returncode if process else None, costs_partial_if_child_not_reaped=not reaped,
        measurement_scope='Whole waited fixed child and full owner RUSAGE_SELF through output validation; wall from module entry. Final small receipt serialization/readback/print and exit excluded. Wait timeout covers child execution; output validation is measured and gated by30wall. Cleanup targets only the launched process group, at most5wall and still fails. No procfs, general subreaper or arbitrary descendant-family proof is claimed.')
    raw = (json.dumps(receipt, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    with (out/'EXTERNAL_COST.json').open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    need((out/'EXTERNAL_COST.json').read_bytes() == raw, 'final owner receipt readback')
    print(raw.decode(), end='', flush=True)
    return 0 if receipt['status'] == 'COMPLETE_WITHIN_BUDGET' else 1


if __name__ == '__main__':
    sys.exit(main())
