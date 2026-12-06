"""One frozen execution; complete candidates are committed before randomness."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

import controls
import relation as rel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def durable_dump(path, value):
    data = rel.canonical(value)+b'\n'
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return len(data)


def sync_directory(path):
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def timed(operation):
    wall, cpu = time.perf_counter(), time.process_time()
    value = operation()
    return value, {'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu}


def archived_float_statistics(value):
    """Map a legacy claim exactly; do not pretend it equals the new target."""
    result = []
    for row in value:
        converted = []
        for scalar in row:
            numerator, denominator = float(scalar).as_integer_ratio()
            if rel.DENOMINATOR**2 % denominator:
                raise ValueError('legacy statistic outside exact claim denominator')
            converted.append(numerator*(rel.DENOMINATOR**2 // denominator))
        result.append(converted)
    return result


def execute(output, protocol):
    frozen = json.loads((HERE/'FREEZE.json').read_text())
    if any(sha(ROOT/name) != expected for name, expected in frozen['files'].items()):
        raise ValueError('source or input freeze mismatch')
    durable_dump(output/'run_lock.json', {'sources': frozen['files'], 'freeze_sha256': sha(HERE/'FREEZE.json'),
        'python': sys.version, 'numpy': np.__version__, 'threadpools': threadpool_info()})
    inputs = {name: ROOT/path for name, path in protocol['inputs'].items()}
    saved = np.load(inputs['negative_arrays'], allow_pickle=False)
    legacy = np.load(inputs['legacy_packets'], allow_pickle=False)
    negative = json.loads(inputs['original_negative'].read_text())
    relabel = json.loads(inputs['relabel_result'].read_text())
    context = {'archival_context': relabel['claimed_current_context'],
        'row_ids': negative['guards'][0]['attempted_metadata']['row_ids'],
        'source_archive_sha256': sha(inputs['negative_arrays']),
        'source_scope': 'verifier-held frozen research arrays, not real-user authorization'}
    p, input_cost = timed(lambda: rel.problem(saved['current_F'], saved['current_R'], context))
    old_p, old_input_cost = timed(lambda: rel.problem(saved['stale_F'], saved['current_R'], context))
    current, current_cost = timed(lambda: rel.exact_statistics(p['f'], p['residual']))
    old, old_cost = timed(lambda: rel.exact_statistics(old_p['f'], old_p['residual']))
    legacy_a = archived_float_statistics(legacy['residual1_client0_A'])
    legacy_g = archived_float_statistics(legacy['residual1_client0_G'])
    changed_a, changed_g = copy.deepcopy(current)
    changed_g[0][0] += 1
    cases = {
        'honest_current_exact': (p, rel.packet(p, *current), True),
        'stale_exact_relabeled_current': (p, rel.packet(p, *old), False),
        'single_entry_delta': (p, rel.packet(p, changed_a, changed_g), False),
        'legacy_rounded_float': (p, rel.packet(p, legacy_a, legacy_g), False),
        'self_chosen_old_input': (old_p, rel.packet(old_p, *old), True),
    }
    assert current != old and current != (legacy_a, legacy_g)
    assert p['primes'] == old_p['primes'] and p['product'] > 2*p['bound']
    commit_start = time.perf_counter()
    packet_bytes = {}
    for name, (problem, value, _) in cases.items():
        rel.open_packet(problem, value, rel.digest(value))
        packet_bytes[name] = durable_dump(output/(name+'.json'), value)
    durable_dump(output/'trusted_current_input.json', p['input'])
    durable_dump(output/'untrusted_substituted_input.json', old_p['input'])
    batch = {'schema': rel.DOMAIN, 'packets': {name: rel.digest(value)
             for name, (_, value, _) in cases.items()}}
    durable_dump(output/'batch_commitment.json', batch)
    sync_directory(output)
    commit_wall = time.perf_counter()-commit_start
    batch_digest = rel.digest(batch)
    # All five immutable payload files and the batch have reached fsync before
    # the first call to secrets.randbelow. No outcome-dependent redraw.
    challenge, challenge_cost = timed(lambda: rel.draw_challenge(p, batch_digest))
    durable_dump(output/'challenge.json', challenge)
    sync_directory(output)
    rows = []
    for name, (problem, value, expected) in cases.items():
        committed = json.loads((output/(name+'.json')).read_text())
        result, cost = timed(lambda: rel.verify(problem, committed, batch['packets'][name], challenge, batch_digest))
        row = {'case': name, 'expected_arithmetic_pass': expected, 'packet_bytes': packet_bytes[name],
               'verification_cost': cost, 'input_trust': 'caller-chosen old input' if name == 'self_chosen_old_input'
               else 'verifier-held current input', **result}
        row['expected_observation'] = row['arithmetic_pass'] == expected
        rows.append(row)
        durable_dump(output/(name+'_verification.json'), row)
        print(json.dumps({'case': name, 'arithmetic_pass': row['arithmetic_pass'],
                          'expected_observation': row['expected_observation']}), flush=True)
    substituted = cases['self_chosen_old_input'][1]
    try:
        rel.open_packet(p, substituted, batch['packets']['self_chosen_old_input'])
        substitution_refused = False
    except ValueError as error:
        substitution_refused = True
        durable_dump(output/'trusted_input_substitution_refusal.json', {'refused': True, 'reason': str(error)})
    control_result = controls.run(p, cases['honest_current_exact'][1], batch['packets']['honest_current_exact'],
                                 challenge, batch_digest)
    durable_dump(output/'controls.json', control_result)
    legacy_differences = {'A_nonzero_entries': sum(x != y for xr, yr in zip(current[0], legacy_a) for x, y in zip(xr, yr)),
        'G_nonzero_entries': sum(x != y for xr, yr in zip(current[1], legacy_g) for x, y in zip(xr, yr)),
        'meaning': 'Exact dyadic target differs from honestly rounded legacy BLAS; this is a new profile.'}
    unchanged = all(sha(ROOT/name) == expected for name, expected in frozen['files'].items())
    report = {'schema': protocol['schema'], 'cases': rows, 'input_source_hashes_unchanged': unchanged,
        'trusted_input_substitution_refused': substitution_refused, 'controls_all_pass': control_result['all_pass'],
        'legacy_difference': legacy_differences, 'n': p['n'], 'r': p['r'], 'c': p['c'],
        'denominator': str(rel.DENOMINATOR), 'entry_bound': str(p['bound']), 'moduli': p['primes'],
        'modulus_product': str(p['product']), 'unique_integer_recovery_range': p['product'] > 2*p['bound'],
        'fixed_false_attempt_probability_upper': {'numerator': '1', 'denominator': str(min(p['primes'])**2)},
        'probability_scope': 'Assumes binding commitment and independent uniform post-commit verifier challenges; Q attempted/aborted/grinding candidates require union bound Q/p_min^2. Not a deployed cryptographic proof.',
        'costs': {'trusted_input_preparation': input_cost, 'old_input_preparation': old_input_cost,
            'exact_current_producer': current_cost, 'exact_stale_producer': old_cost,
            'commit_serialization_fsync_wall_seconds': commit_wall, 'challenge_generation': challenge_cost},
        'current_input_raw_float_bytes': saved['current_F'].nbytes+saved['current_R'].nbytes,
        'legacy_float_statistic_numeric_bytes': legacy['residual1_client0_A'].nbytes+legacy['residual1_client0_G'].nbytes,
        'batch_commitment': batch_digest, 'challenge_file_sha256': sha(output/'challenge.json'),
        'all_expected_observations': all(row['expected_observation'] for row in rows)
            and substitution_refused and control_result['all_pass'] and unchanged}
    durable_dump(output/'report.json', report)
    if not report['all_expected_observations']:
        raise AssertionError('frozen expected observation failed; do not redraw challenges')


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    # Require an existing parent, then durably publish this one new directory.
    args.output.mkdir(exist_ok=False)
    sync_directory(args.output.parent)
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    result = {'exit_code': 1, 'status': 'failed'}
    try:
        with threadpool_limits(limits=1):
            execute(args.output, protocol)
        result = {'exit_code': 0, 'status': 'completed'}
    except Exception as error:
        result.update({'error': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()})
        durable_dump(args.output/'failure.json', result)
    result.update({'wall_seconds_after_imports': time.perf_counter()-wall,
                   'cpu_seconds_after_imports': time.process_time()-cpu})
    durable_dump(args.output/'execution.json', result)
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
