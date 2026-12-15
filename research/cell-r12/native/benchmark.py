"""Paired local timing of the actual learning loop and its update primitive.

This development benchmark is disjoint from the frozen efficacy panel.
Wall-clock measurements describe this host under its observed load only.
"""
import argparse
import hashlib
import json
import os
import platform
import statistics
import tempfile
import time
from pathlib import Path

import numpy as np

from bridge import FixedLearner, divide_toward_zero
from kernels import Q, W
from model import TASKS, digest, empty_snapshot, execute_episode, seed_for
from native import build


def percentile(values, fraction):
    return float(np.quantile(values, fraction, method='linear'))


def benchmark(folder, repetitions, updates):
    native, manifest = build(folder)
    admitted, admitted_manifest = build(folder / 'admitted', admitted=True)
    shifted, shifted_manifest = build(folder / 'shifted', admitted=True, shifts=True)
    machines = {'native': native, 'admitted': admitted, 'shifted': shifted}
    rows = []
    initial = np.random.default_rng(seed_for('r12-native-timing-arrays'))
    for actions in (2, 3):
        w0 = initial.integers(-W, W + 1, (actions, 577), dtype=np.int64)
        e0 = initial.integers(0, Q + 1, (actions, 577), dtype=np.int64)
        phi = initial.integers(0, Q + 1, 577, dtype=np.int64)
        decay = int(.891 * Q)
        for repeat in range(repetitions):
            outputs = {}
            order = ('native', 'admitted', 'shifted', 'reference')
            if repeat % 2 == 0:
                order = tuple(reversed(order))
            for backend in order:
                w, e = w0.copy(), e0.copy()
                start = time.perf_counter_ns()
                for i in range(updates):
                    action = i % actions
                    step = Q // 17 if i % 2 else -Q // 19
                    if backend in machines:
                        machines[backend].update(w, e, phi, action, decay, step)
                    else:
                        e = e * decay // Q
                        e[action] = np.maximum(e[action], phi)
                        addition = divide_toward_zero(e * step, Q)
                        w = np.clip(w + addition, -W, W)
                elapsed = time.perf_counter_ns() - start
                final = hashlib.sha256(w.tobytes() + e.tobytes()).hexdigest()
                outputs[backend] = final
                rows.append({'kind': 'update-array', 'actions': actions, 'repetition': repeat,
                             'backend': backend, 'updates': updates, 'coordinates': w.size * updates,
                             'nanoseconds': elapsed, 'state_sha256': final})
            assert outputs['native'] == outputs['reference']
            assert outputs['admitted'] == outputs['reference']
            assert outputs['shifted'] == outputs['reference']
    for task in TASKS:
        snapshot = empty_snapshot(task, rich=True)
        for repeat in range(repetitions):
            results = {}
            order = ('native', 'admitted', 'shifted', 'reference', 'float')
            if repeat % 2 == 0:
                order = tuple(reversed(order))
            for backend in order:
                seed = seed_for('r12-native-timing-episode', task, repeat)
                factory = ((lambda s: FixedLearner(s, machines[backend]))
                           if backend in machines else (
                           FixedLearner if backend == 'reference' else None))
                start = time.perf_counter_ns()
                result = execute_episode(snapshot, task, seed, learner_factory=factory)
                elapsed = time.perf_counter_ns() - start
                results[backend] = result
                rows.append({'kind': 'closed-loop', 'task': task, 'repetition': repeat,
                             'backend': backend, 'steps': result['steps'], 'nanoseconds': elapsed,
                             'trajectory_digest': result['trajectory_digest'],
                             'state_digest': result['final_state_digest'], 'return': result['reward_01']})
            for key in ('trajectory_digest', 'final_state_digest', 'steps', 'reward_01', 'op_counts'):
                assert results['native'][key] == results['reference'][key]
                assert results['admitted'][key] == results['reference'][key]
                assert results['shifted'][key] == results['reference'][key]
    summaries = []
    keys = sorted({(r['kind'], r.get('task', str(r.get('actions')))) for r in rows})
    for kind, task in keys:
        for backend in ('native', 'admitted', 'shifted', 'reference', 'float'):
            selected = [r for r in rows if r['kind'] == kind and r['backend'] == backend
                        and r.get('task', str(r.get('actions'))) == task]
            if not selected:
                continue
            durations = [r['nanoseconds'] / 1e6 for r in selected]
            ns_per_work = [r['nanoseconds'] / r.get('updates', r.get('steps')) for r in selected]
            summaries.append({'kind': kind, 'task_or_actions': task, 'backend': backend,
                              'runs': len(selected), 'median_ms': statistics.median(durations),
                              'min_ms': min(durations), 'max_ms': max(durations),
                              'median_ns_per_update_or_step': statistics.median(ns_per_work),
                              'sample_p95_ms': percentile(durations, .95)})
    return {'scope': 'local development timing, not a provider capacity or efficacy result',
            'host': {'platform': platform.platform(), 'python': platform.python_version(),
                     'numpy': np.__version__, 'cpu_count': os.cpu_count(),
                     'load_average_at_end': os.getloadavg()},
            'repetitions': repetitions, 'producer': manifest, 'admitted_producer': admitted_manifest,
            'shifted_producer': shifted_manifest,
            'sources': {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                        for name in ('benchmark.py', 'bridge.py', 'native.py', 'kernels.py')},
            'rows_digest': digest(rows),
            'summary': summaries, 'rows': rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--record', required=True, type=Path)
    parser.add_argument('--repetitions', default=9, type=int)
    parser.add_argument('--updates', default=512, type=int)
    args = parser.parse_args()
    assert args.repetitions >= 3 and args.updates >= 1
    with tempfile.TemporaryDirectory(prefix='cell12-benchmark-') as folder:
        report = benchmark(Path(folder), args.repetitions, args.updates)
    args.record.write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    print(json.dumps(report['summary'], indent=2))
