"""Frozen same-claim comparison; no learner, feature or candidate refitting."""
import argparse
import hashlib
from itertools import permutations
import json
import os
from pathlib import Path
from statistics import median
import sys
import time
import traceback

sys.dont_write_bytecode = True
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

import controls
import integer_relation as integer

base = integer.base
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    data = base.canonical(value)+b'\n'
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return len(data)


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def timed(operation):
    wall, cpu = time.perf_counter(), time.process_time()
    value = operation()
    return value, {'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu}


def prepare_input(protocol, frozen):
    paths = {key: ROOT/protocol['inputs'][key] for key in ['negative_arrays', 'trusted_input']}
    for path in paths.values():
        if sha(path) != frozen['files'][str(path.relative_to(ROOT))]:
            raise ValueError('archival input hash changed')
    statement = json.loads(paths['trusted_input'].read_text())
    with np.load(paths['negative_arrays'], allow_pickle=False) as saved:
        p = base.problem(saved['current_F'], saved['current_R'], statement['context'])
    if p['input'] != statement:
        raise ValueError('reconstructed trusted input identity differs')
    return p


def execute(output, protocol):
    frozen = json.loads((HERE/'FREEZE.json').read_text())
    if any(sha(ROOT/path) != digest for path, digest in frozen['files'].items()):
        raise ValueError('frozen source/input changed')
    dump(output/'run_lock.json', {'files': frozen['files'], 'freeze_sha256': sha(HERE/'FREEZE.json'),
        'python': sys.version, 'numpy': np.__version__, 'threadpools': threadpool_info()})
    p, preparation = timed(lambda: prepare_input(protocol, frozen))
    names = ['honest_current_exact', 'stale_exact_relabeled_current', 'single_entry_delta',
             'legacy_rounded_float', 'self_chosen_old_input']
    packets = {name: json.loads((ROOT/protocol['inputs'][name]).read_text()) for name in names}
    batch = {'schema': base.DOMAIN, 'study': protocol['schema'], 'freeze_sha256': sha(HERE/'FREEZE.json'),
             'packets': {name: base.digest(value) for name, value in packets.items()}}
    commit_start = time.perf_counter()
    packet_sizes = {name: dump(output/(name+'.json'), value) for name, value in packets.items()}
    if any((output/(name+'.json')).read_bytes() != (ROOT/protocol['inputs'][name]).read_bytes() for name in names):
        raise ValueError('saved claims changed during copy')
    dump(output/'batch_commitment.json', batch)
    dump(output/'trusted_input.json', p['input'])
    sync_directory(output)
    commit_seconds = time.perf_counter()-commit_start
    batch_digest = base.digest(batch)
    crt, crt_challenge_cost = timed(lambda: base.draw_challenge(p, batch_digest))
    exact, integer_challenge_cost = timed(lambda: integer.draw_challenge(p, batch_digest))
    challenge_sizes = {'crt31': dump(output/'crt_challenge.json', crt),
                       'integer': dump(output/'integer_challenge.json', exact)}
    sync_directory(output)

    def invoke(arm, problem, value, expected):
        if arm == 'crt31_full_verify':
            return base.verify(problem, value, expected, crt, batch_digest)
        if arm == 'integer_full_verify':
            return integer.verify(problem, value, expected, exact, batch_digest)
        if arm == 'symmetric_exact_recompute_verify':
            return integer.symmetric_recompute(problem, value, expected)
        raise ValueError('unknown arm')

    control_result, altered = controls.execute(p, packets, batch, exact, batch_digest, protocol['arms'], invoke)
    dump(output/'controls.json', control_result)
    dump(output/'postchallenge_altered_claim.json', altered)
    if not control_result['all_pass']:
        raise AssertionError('frozen control failed; do not redraw')

    def full_call(scope, arm):
        problem = p if scope == 'reuse_prepared_input' else prepare_input(protocol, frozen)
        value = json.loads((output/'honest_current_exact.json').read_text())
        return invoke(arm, problem, value, batch['packets']['honest_current_exact'])

    rows = []
    orders = list(permutations(protocol['arms']))
    for scope in protocol['scopes']:
        schedule = [(True, -1, protocol['arms'])] + [
            (False, block, orders[block % len(orders)])
            for block in range(protocol['timing']['measured_blocks_per_scope'])]
        for warmup, block, order in schedule:
            for position, arm in enumerate(order):
                call_wall, call_cpu = time.perf_counter(), time.process_time()
                result, failure = None, None
                try:
                    result = full_call(scope, arm)
                except Exception as error:
                    failure = error
                finally:
                    cost = {'wall_seconds': time.perf_counter()-call_wall,
                            'cpu_seconds': time.process_time()-call_cpu}
                row = {'scope': scope, 'warmup': warmup, 'block': block, 'position': position,
                       'arm': arm, 'cost': cost, 'result': result}
                if failure is not None:
                    row['error'] = {'type': type(failure).__name__, 'message': str(failure),
                                    'traceback': ''.join(traceback.format_exception(failure))}
                rows.append(row)
                with (output/'observations.jsonl').open('ab') as stream:
                    stream.write(base.canonical(row)+b'\n')
                    stream.flush()
                    os.fsync(stream.fileno())
                if failure is not None:
                    raise failure
                if not result['arithmetic_pass']:
                    raise AssertionError('honest fixed claim verification failed')
        print(json.dumps({'scope': scope, 'complete_observations': sum(r['scope'] == scope for r in rows)}), flush=True)

    summaries = []
    for scope in protocol['scopes']:
        medians = {arm: median(row['cost']['wall_seconds'] for row in rows
                   if row['scope'] == scope and row['arm'] == arm and not row['warmup']) for arm in protocol['arms']}
        summaries.append({'scope': scope, 'wall_medians_seconds': medians,
            'crt_over_integer_ratio_of_medians': medians['crt31_full_verify']/medians['integer_full_verify'],
            'symmetric_recompute_over_integer_ratio_of_medians': medians['symmetric_exact_recompute_verify']/medians['integer_full_verify']})
    unchanged = all(sha(ROOT/path) == digest for path, digest in frozen['files'].items())
    report = {'schema': protocol['schema'], 'summaries': summaries, 'observations': len(rows),
        'measured_observations': sum(not row['warmup'] for row in rows),
        'controls': len(control_result['checks']), 'controls_all_pass': control_result['all_pass'],
        'input_and_source_hashes_unchanged': unchanged,
        'all_honest_calls_pass': all(row['result']['arithmetic_pass'] for row in rows),
        'one_time_costs': {'common_input_preparation': preparation,
            'commit_serialization_fsync_wall_seconds': commit_seconds,
            'crt_challenge_generation': crt_challenge_cost, 'integer_challenge_generation': integer_challenge_cost},
        'packet_bytes': packet_sizes, 'challenge_bytes': challenge_sizes,
        'n': p['n'], 'r': p['r'], 'c': p['c'], 'moduli': p['primes'],
        'integer_multiplication_main_terms': 2*(2*p['n']*p['r']+p['n']*p['c']+p['r']**2+p['r']*p['c']),
        'symmetric_recompute_multiplications': p['n']*(p['r']*(p['r']+1)//2+p['r']*p['c']),
        'fixed_false_integer_attempt_bound': {'numerator': '1', 'denominator': str(1 << 64)},
        'batch_commitment': batch_digest,
        'scope': 'Same exact claim, one fixed shape, all complete verification costs. Reconstructed input is not OS/process-cold; repeated challenges add no security rounds. No source, privacy, utility or production claim.'}
    report['all_pass'] = report['all_honest_calls_pass'] and report['controls_all_pass'] and unchanged
    dump(output/'report.json', report)
    if not report['all_pass']:
        raise AssertionError('follow-up gate failed')


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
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
        dump(args.output/'failure.json', result)
    result.update({'wall_seconds_after_imports': time.perf_counter()-wall,
                   'cpu_seconds_after_imports': time.process_time()-cpu})
    dump(args.output/'execution.json', result)
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
