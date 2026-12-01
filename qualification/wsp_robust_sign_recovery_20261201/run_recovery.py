"""Audited recovery runner. The original disclosed-data algorithm is unchanged."""
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import subprocess
import time

HERE = Path(__file__).parent
EXPECTED_INPUT = '4ac684ff2e36b4ea3df672e89a39000edaa7e7807ad270eb0d60b0713d071beb'
EXPECTED_OUTPUT = 'ba459608aab580bff6f93bf33f885c4542b802bb44936d9a9ee32d8efd3cbaed'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    temporary = path.with_suffix(path.suffix + '.new')
    with temporary.open('w') as handle:
        json.dump(value, handle, indent=2)
        handle.write('\n')
        handle.flush()
        import os
        os.fsync(handle.fileno())
    temporary.replace(path)


def downward(value):
    result = float(value)
    if F(result) > value:
        result = math.nextafter(result, -math.inf)
    assert F(result) <= value
    return result


def main():
    attempt = HERE / 'RECOVERY_EXECUTION_ATTEMPT1.json'
    if attempt.exists():
        raise RuntimeError('Attempt already exists: reconcile it before any new execution')
    spec = importlib.util.spec_from_file_location('disclosed_replay', HERE / 'replay.py')
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    seal = json.loads((HERE / 'PRE_EXECUTION_SEAL.private.json').read_text())
    assert digest(HERE / 'INPUT.private.bin') == seal['input_sha256'] == EXPECTED_INPUT
    oracle = replay.REPO / 'wsp_robust_actual_replay_20261201/validate.py'
    assert digest(oracle) == 'c03df07b0595f043c31b3bf8309d3ccc15ca7733663ab7306188d7702e552449'
    for ordinal, pin in enumerate(seal['disclosed_input_pins']):
        folder = replay.CONFIRM / f'world_{ordinal:03}'
        for name, key in [('arrays.private.npz', 'arrays_sha256'), ('graph.private.json.gz', 'graph_sha256')]:
            assert digest(folder / name) == pin[key]
    state = {'schema': 'hepta.robust-sign-recovery-execution.v2',
             'started_utc': datetime.now(timezone.utc).isoformat(),
             'status': 'ADMITTED_BEFORE_NATIVE_EXECUTION',
             'input_sha256_matches_original': True, 'graph_and_array_pins_checked_before_execution': 128,
             'oracle_sha256_checked_before_execution': True, 'stages': [],
             'new_random_worlds': 0, 'original_lost_attempt_reclassified': False}
    save(attempt, state)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    result = subprocess.run([str(HERE / 'robust_terminal'), str(HERE / 'INPUT.private.bin'),
                             str(HERE / 'OUTPUT.private.bin')], capture_output=True, text=True, timeout=30)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    state['stages'].append({'stage': 'native_guard', 'exit_code': result.returncode,
        'wall_seconds': time.perf_counter() - start,
        'child_cpu_seconds': after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
        'stdout': result.stdout, 'stderr': result.stderr})
    state['status'] = 'NATIVE_RETURNED'
    save(attempt, state)
    assert result.returncode == 0
    assert digest(HERE / 'OUTPUT.private.bin') == EXPECTED_OUTPUT
    start = time.process_time()
    replay.verify()
    state['stages'].append({'stage': 'exact_fraction_verification', 'cpu_seconds': time.process_time() - start})
    state['status'] = 'NATIVE_AND_EXACT_VERIFICATION_PASSED'
    state['output_sha256_matches_original_record'] = True
    save(attempt, state)
    observations = json.loads((HERE / 'OBSERVATIONS.private.json').read_text())
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    certificates = []
    for domain in ('IID', 'OOD'):
        for radius in protocol['posterior_absolute_error_radii']:
            worlds = [w for w in observations if w['domain'] == domain and w['posterior_error_radius'] == radius]
            assert len(worlds) == 64
            for index, tv in enumerate(protocol['transition_total_variation_radii']):
                values = [F(*map(int, w['robust_certificates'][index]['lower_gain_fraction'])) for w in worlds]
                mean = sum(values, F(0)) / len(values)
                certificates.append({'domain': domain, 'posterior_radius': radius, 'transition_tv_radius': tv,
                    'exact_mean_fraction': [str(mean.numerator), str(mean.denominator)],
                    'mean_downward_binary64': downward(mean), 'minimum_world_lower': downward(min(values)),
                    'strict_positive_worlds': sum(v > 0 for v in values)})
    strict = {'schema': 'hepta.robust-sign-strict-means.v2', 'certificates': certificates,
              'averaging_law': 'Uniform empirical 64-world law separately in IID and OOD',
              'future_distribution_calibrated': False, 'gross_utility_only': True,
              'additional_utility_cost_upper_bound': None, 'net_utility_guarantee': False,
              'unknown_world_law_worst_case_lower': 0.0, 'production_adoption': False}
    save(HERE / 'CERTIFIED_MEANS.json', strict)
    state['status'] = 'RECOVERY_COMPLETE_AWAITING_INDEPENDENT_AUDIT'
    state['strict_mean_certificates'] = len(certificates)
    state['completed_utc'] = datetime.now(timezone.utc).isoformat()
    save(attempt, state)
    print(json.dumps({'status': state['status'], 'original_output_hash_matches': True,
                      'strict_mean_certificates': len(certificates)}))


if __name__ == '__main__':
    main()
