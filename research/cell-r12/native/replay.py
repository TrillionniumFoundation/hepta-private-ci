"""Compare native and independent Q20 learners on actual action-dependent trajectories."""

import argparse
import json
import tempfile
from pathlib import Path

from bridge import FixedLearner
from model import TASKS, digest, empty_snapshot, execute_episode, mutate, seed_for
from native import build


def compare(output, admitted=False, shifts=False):
    native, manifest = build(output, admitted=admitted, shifts=shifts)
    rows = []
    totals = {'episodes': 0, 'steps': 0, 'direct_hia_calls': 0,
              'coordinate_updates': 0, 'float_same_actions_and_observations': 0}
    for task in TASKS:
        for repetition in range(3):
            state = empty_snapshot(task)
            floating = empty_snapshot(task)
            for generation in range(3):
                for episode in range(3):
                    seed = seed_for('r12-native-qualification', task, repetition, generation, episode)
                    workers = []

                    def native_factory(snapshot):
                        worker = FixedLearner(snapshot, native)
                        workers.append(worker)
                        return worker

                    reference = execute_episode(state, task, seed, learner_factory=FixedLearner)
                    actual = execute_episode(state, task, seed, learner_factory=native_factory)
                    ordinary = execute_episode(floating, task, seed)
                    for key in ('reward_01', 'steps', 'op_counts', 'trajectory_digest',
                                'final_state_digest', 'final_snapshot'):
                        assert actual[key] == reference[key], (task, repetition, generation, episode, key)
                    row = {'task': task, 'repetition': repetition, 'generation': generation,
                           'episode': episode, 'seed': seed, 'steps': actual['steps'],
                           'fixed_return': actual['reward_01'], 'float_return': ordinary['reward_01'],
                           'trajectory_digest': actual['trajectory_digest'],
                           'state_digest': actual['final_state_digest'],
                           'float_trajectory_digest': ordinary['trajectory_digest'],
                           'hia_calls': workers[0].native_calls,
                           'coordinate_updates': workers[0].coordinate_updates,
                           'centers': len(state['centers'])}
                    rows.append(row)
                    totals['episodes'] += 1
                    totals['steps'] += actual['steps']
                    totals['direct_hia_calls'] += workers[0].native_calls
                    totals['coordinate_updates'] += workers[0].coordinate_updates
                    totals['float_same_actions_and_observations'] += (
                        ordinary['trajectory_digest'] == actual['trajectory_digest'])
                    state, floating = actual['final_snapshot'], ordinary['final_snapshot']
                state, _ = mutate(state, 'grow_error')
                floating, _ = mutate(floating, 'grow_error')
    return {'scope': 'implementation qualification on public simulated control tasks; not a new efficacy audit',
            'arithmetic': 'Q20 round-to-nearest host conversion, integer division toward zero',
            'producer': manifest, 'totals': totals, 'trajectory_rows_digest': digest(rows), 'rows': rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--record', type=Path)
    parser.add_argument('--admitted', action='store_true')
    parser.add_argument('--shifts', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='cell12-control-') as folder:
        result = compare(Path(folder), admitted=args.admitted, shifts=args.shifts)
    report = json.dumps(result, sort_keys=True, indent=2) + '\n'
    if args.record:
        args.record.write_text(report)
    print(json.dumps({'totals': result['totals'], 'rows_digest': result['trajectory_rows_digest']}, indent=2))
