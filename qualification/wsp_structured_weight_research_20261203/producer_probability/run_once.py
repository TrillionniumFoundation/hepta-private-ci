"""One source-audited, waited child; no arbitrary descendant containment claim."""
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


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    need(sys.flags.optimize == 0, 'ordinary interpreter profile')
    raw = Path(args.protocol).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == args.protocol_sha256, 'frozen protocol')
    p = json.loads(raw)
    need(p['status'] == 'FROZEN_AFTER_STATIC_PEER' and p['budget'] == {'combined_CPU_seconds': 40, 'wall_seconds': 60}, 'fixed one-attempt budget')
    need(p['owner_contract'] == 'PINNED_SOURCE_AUDITED_SINGLE_WAITED_CHILD_NOT_ARBITRARY_DESCENDANT_CONTAINMENT', 'honest owner scope')
    need(pin(Path(__file__)) == p['owner_source'] and pin(Path(p['source']['path'])) == p['source'], 'actual owner and science bytes')
    out = Path(p['owner_output']); out.mkdir(parents=True, exist_ok=False)
    science = Path(p['output']); need(not science.exists(), 'new scientific output')
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    receipt = {'schema': 'hepta.producer.probability-single-child-owner.v1', 'source': p['source'],
        'protocol_sha256': args.protocol_sha256, 'child_creation_attempts': 0, 'confirmed_child_launches': 0,
        'automatic_retries': 0, 'procfs_enumeration_used': False,
        'arbitrary_descendant_runtime_completeness_proved': False, 'owner_contract': p['owner_contract'],
        'production_eligible': False}
    try:
        env = dict(os.environ)
        for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[key] = '1'
        need(60-(time.monotonic()-ENTRY_WALL) > 0, 'owner prevalidation exhausted wall budget')
        with (out/'STDOUT.raw').open('xb') as stdout, (out/'STDERR.raw').open('xb') as stderr:
            receipt['child_creation_attempts'] = 1
            process = subprocess.Popen([sys.executable, p['source']['path'], '--protocol', args.protocol,
                '--protocol-sha256', args.protocol_sha256], env=env, cwd=out, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, start_new_session=True)
            receipt['confirmed_child_launches'] = 1
            process.wait(timeout=max(.001, 60-(time.monotonic()-ENTRY_WALL)))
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
        work, aggregate = result.get('work', {}), result.get('aggregate', {})
        checks['complete_status'] = result.get('status') in ('COMPLETE_ALL_ORIGINAL_PRODUCER_WORDS_MATCH', 'COMPLETE_PRODUCER_NUMERIC_DIFFERENCES_OBSERVED')
        checks['complete_population'] = (work.get('original_worlds') == 16 and work.get('states') == work.get('semantic_complete_rows') == 8688
            and work.get('oracle_posterior_calls') == 8688 and work.get('outgoing_probability_words') == 9449
            and work.get('probability_oracle_constructions') == 16)
        expected_words = {'public43': 373584, 'mass33': 286704, 'bank9': 78192, 'posterior': 8688, 'terminal6': 52128, 'edge_probabilities': 9449}
        checks['complete_component_words'] = all(aggregate.get(k+'_F64_words') == value for k, value in expected_words.items())
        checks['complete_numeric_comparisons'] = all(type(aggregate.get(k+'_bitwise_mismatch_words')) is int
            and 0 <= aggregate[k+'_bitwise_mismatch_words'] <= value for k, value in expected_words.items())
        exact = all(aggregate.get(k+'_bitwise_mismatch_words') == 0 for k in expected_words)
        checks['no_tolerance_identity_upgrade'] = (result.get('observed_original_representation_and_probability_bytes_qualified') is exact
            and (result.get('status') == 'COMPLETE_ALL_ORIGINAL_PRODUCER_WORDS_MATCH') is exact)
        checks['zero_undeclared_compute'] = all(work.get(key) == 0 for key in ('new_neural_forwards', 'new_hidden_forwards',
            'new_RN_neural_replays', 'new_policy_DP', 'new_optimal_DP', 'new_worlds', 'optimizer_steps', 'parameter_candidates',
            'forbidden_neural_or_DP_attempts'))
        checks['matrix_work_accounted'] = (type(work.get('checked_mm_calls')) is int and work['checked_mm_calls'] > 0
            and work['checked_mm_calls'] == work.get('checked_mm_matmul_audits') == result.get('checked_mm_audit', {}).get('count')
            and type(work.get('checked_mm_reference_scalar_products')) is int and work['checked_mm_reference_scalar_products'] > 0)
        checks['cost_fields_finite'] = all(finite(row.get(key)) for row in (cost, result.get('phase_cost_before_final_write', {}))
            for key in ('whole_child_CPU_seconds', 'wall_seconds_since_module_entry', 'maxrss_KiB'))
        checks['protected_scope'] = all(result.get(key) is False for key in ('production_eligible', 'probabilities_renormalized',
            'new_model_hidden_Q_B_or_value_replay', 'global_backend_equivalence_proved', 'physical_market_truth_proved',
            'First_Passage_Reset_or_financial_Call_Put_equivalence_proved', 'NDU_recursive_objective_bridge_proved',
            'learned_B49_used_for_observation_probabilities'))
        artifact_checks = []
        artifact_paths = set()
        for artifact in result.get('artifacts', []):
            path = Path(artifact['path'])
            need(path.parent == science and path not in artifact_paths, 'unique output artifact under scientific output')
            artifact_paths.add(path)
            artifact_checks.append(pin(path) == {key: artifact[key] for key in ('path', 'bytes', 'sha256')})
        checks['all_eighty_artifacts_bound'] = len(artifact_checks) == 80 and all(artifact_checks)
        receipt['result'] = pin(science/'RESULT.json'); receipt['child_complete_cost'] = pin(science/'COMPLETE_COST.json')
        receipt['work'] = work; receipt['aggregate'] = aggregate
        receipt['science_status'] = result.get('status'); receipt['observed_bytes_qualified'] = exact
    except Exception as error:
        receipt['evidence_error'] = {'type': type(error).__name__, 'message': str(error)}
        checks['evidence_complete'] = False
    checks['source_still_bound'] = pin(Path(p['source']['path'])) == p['source']
    reaped = process is not None and process.poll() is not None
    checks['clean_fixed_child_exit'] = (reaped and process.returncode == 0 and 'exception' not in receipt
        and 'owned_group_cleanup_error' not in receipt and not (science/'FAILURE.json').exists())
    after = resource.getrusage(resource.RUSAGE_CHILDREN); own = resource.getrusage(resource.RUSAGE_SELF)
    child_CPU = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    owner_CPU = own.ru_utime+own.ru_stime; wall = time.monotonic()-ENTRY_WALL
    checks['complete_budget'] = all(finite(v) for v in (child_CPU, owner_CPU, wall)) and child_CPU+owner_CPU <= 40 and wall <= 60
    receipt.update(status='COMPLETE_WITHIN_BUDGET' if all(checks.values()) else 'FAILED_INCOMPLETE_OR_OVER_BUDGET_NO_RETRY', checks=checks,
        waited_child_CPU_seconds=child_CPU, full_owner_CPU_seconds=owner_CPU, combined_CPU_seconds=child_CPU+owner_CPU, wall_seconds=wall,
        child_reaped=reaped, child_exit_code=process.returncode if process else None, costs_partial_if_child_not_reaped=not reaped,
        measurement_scope='Whole waited fixed child and full owner through all output/hash validation; wall from module entry. Final small receipt serialization/readback/print/exit excluded. Output verification is measured and gated by60wall; no asynchronous postchild watchdog. Cleanup only launched group, at most5wall and always failure. No procfs/subreaper/arbitrary descendant proof.')
    raw = (json.dumps(receipt, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    with (out/'EXTERNAL_COST.json').open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    need((out/'EXTERNAL_COST.json').read_bytes() == raw, 'owner receipt readback')
    print(raw.decode(), end='', flush=True)
    return 0 if receipt['status'] == 'COMPLETE_WITHIN_BUDGET' else 1


if __name__ == '__main__':
    sys.exit(main())
