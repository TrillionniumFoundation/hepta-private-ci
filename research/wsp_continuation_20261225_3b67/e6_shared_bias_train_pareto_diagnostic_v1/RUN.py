"""One secondary TRAIN-only classification of the already complete curve.

The selected candidate and held-out design remain fixed. No model or PMF runs.
"""
from fractions import Fraction
from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import resource
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
L = HERE.parent
E = Path('/tmp/wsp3b67_local_event_run_v2')
F = L / 'e6_actual_radius_frontier_local_v2'
PINS = {
    'curve': {'bytes': 1246721, 'sha256': 'abf2899e2e400c947cee88d0c75b50c442889ab85f2a9778de3918f8a765e68c'},
    'event': {'bytes': 61380, 'sha256': '044266301e56fcfe60c04bf8d7d7bdc8a959f3b1436100a0ccd2fdd969bb2bd3'},
    'frontier': {'bytes': 51549, 'sha256': 'dedc40769bb518972c705226531f3f9e480838ce5963142680f7413705bceefd'},
    'candidate': {'bytes': 32, 'sha256': '1e87aa7691a1c74ad085fd0a02837dd0f3fc6f3dee10e9089d5b65947f80ea85'},
}


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def fraction(x):
    need(type(x) is dict and set(x) == {'numerator', 'denominator'}, 'FRACTION_FIELDS')
    p, q = int(x['numerator']), int(x['denominator'])
    need(q > 0 and max(abs(p).bit_length(), q.bit_length()) <= 262144, 'FRACTION_BOUND')
    v = Fraction(p, q)
    need((v.numerator, v.denominator) == (p, q), 'REDUCED_FRACTION')
    return v


def stable(p, expected):
    a = p.stat()
    b = p.read_bytes()
    z = p.stat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(a) == fields(z) and pin(b) == expected, 'UNCHANGED_INPUT')
    return b


def main():
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, 'ISOLATED_ENTRY')
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(19 - os.getpriority(os.PRIO_PROCESS, 0))
    def expired(*_):
        raise TimeoutError('SECONDARY_DIAGNOSTIC_LIMIT')
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(25)
    sys.set_int_max_str_digits(100000)
    started, cpu = time.monotonic(), time.process_time()
    out = HERE / 'run_q1'
    out.mkdir(mode=0o700, exist_ok=False)
    paths = {'curve': E / 'run_q1/CURVE.private.jsonl.gz', 'event': E / 'run_q1/RESULT.json',
             'frontier': F / 'run_q1/RESULT.json', 'candidate': F / 'run_q1/B2_CANDIDATE.private.f64le'}
    raw = {k: stable(p, PINS[k]) for k, p in paths.items()}
    event, frontier = json.loads(raw['event']), json.loads(raw['frontier'])
    need(event['passed'] and frontier['passed'] and event['source_and_inputs_after_equal']
         and frontier['source_and_inputs_after_equal'], 'COMPLETED_ORIGINAL_TRAIN_RESULTS')
    need(frontier['curve'] == PINS['curve'] and frontier['event_result'] == PINS['event']
         and frontier['proposal_identity'] == PINS['candidate'], 'ONE_UNCHANGED_CANDIDATE')
    selection = frontier['selection']
    cutoff = selection['feasible_left_endpoints']
    need(cutoff == 885 and selection['first_infeasible_left_endpoint']['cell_index'] == cutoff
         and fraction(selection['radius_squared']) == 1, 'EXACT_PREVIOUS_RADIUS_PREFIX')
    baseline = {k: fraction(v) for k, v in frontier['baseline_metrics'].items()}
    rows, counts, previous_end, decoded = [], {}, 0, 0
    best_pareto = None
    with gzip.GzipFile(fileobj=io.BytesIO(raw['curve'])) as stream:
        for i, line in enumerate(stream):
            decoded += len(line)
            need(i < 887 and len(line) <= 1 << 20 and decoded <= 8 << 20, 'COMPLETE_CURVE_BOUNDS')
            x = json.loads(line)
            need(x['word_start'] == previous_end and x['word_end_exclusive'] > x['word_start'], 'ORDERED_PARTITION')
            previous_end = x['word_end_exclusive']
            metrics = {k: fraction(x[k]) for k in ('mean', 'risk', 'calls', 'J')}
            need(metrics['J'] == metrics['mean'] - metrics['risk'] / 4 - metrics['calls'] / 100, 'ORIGINAL_OBJECTIVE')
            if i == 0:
                need(metrics == baseline, 'ZERO_EDIT_BASELINE')
            flags = {'mean_ge': metrics['mean'] >= baseline['mean'],
                     'risk_le': metrics['risk'] <= baseline['risk'],
                     'calls_le': metrics['calls'] <= baseline['calls'],
                     'J_gt': metrics['J'] > baseline['J']}
            feasible = i < cutoff
            pareto = flags['mean_ge'] and flags['risk_le'] and flags['calls_le']
            row = {'cell_index': i, 'within_predeclared_radius': feasible,
                   **flags, 'weak_component_pareto': pareto,
                   'component_pareto_and_strict_J': pareto and flags['J_gt']}
            rows.append(row)
            if feasible:
                for k, v in flags.items():
                    counts[k] = counts.get(k, 0) + int(v)
                counts['weak_component_pareto'] = counts.get('weak_component_pareto', 0) + int(pareto)
                counts['component_pareto_and_strict_J'] = counts.get('component_pareto_and_strict_J', 0) + int(pareto and flags['J_gt'])
                if pareto and (best_pareto is None or metrics['J'] > best_pareto[0]):
                    best_pareto = metrics['J'], i, x
    need(len(rows) == 887 and decoded == 6364997, 'NO_PARTIAL_DIAGNOSTIC')
    for k, p in paths.items():
        need(stable(p, PINS[k]) == raw[k], 'UNCHANGED_AFTER_DIAGNOSTIC')
    result = {'schema': 'hepta.e6.secondary-train-pareto-diagnostic.v1', 'passed': True,
              'scope': 'Secondary analysis after observing TRAIN candidate; no new holdout access or candidate replacement.',
              'original_inputs': PINS, 'source': pin(Path(__file__).read_bytes()),
              'curve_cells': len(rows), 'radius_feasible_cells': cutoff, 'counts': counts,
              'best_pareto_cell': None if best_pareto is None else best_pareto[1],
              'best_pareto_saved_metrics': None if best_pareto is None else best_pareto[2],
              'original_selected_cell': selection['selected']['cell_index'],
              'all_classifications': rows, 'source_inputs_unchanged': True,
              'candidate_changed': False, 'new_model_PMF_gradient_TEST_calls': 0,
              'adoption_authorized': False, 'new_candidate_produced': False,
              'CPU_seconds': time.process_time() - cpu, 'wall_seconds': time.monotonic() - started}
    signal.alarm(0)
    output = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    need(len(output) <= 2 << 20, 'OUTPUT_BOUND')
    with (out / 'RESULT.json').open('xb') as f:
        f.write(output)
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({'passed': True, 'counts': counts, 'best_pareto_cell': result['best_pareto_cell'],
                      'RESULT': pin(output)}, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
