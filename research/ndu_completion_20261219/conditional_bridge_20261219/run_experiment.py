"""Train only on train labels, then freeze public-input-only generation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
from bridge import Topology, fit, generate, initial_logits, probabilities


def identity(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--train-targets', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    plan = json.loads((root / 'PLAN.json').read_text())
    frozen = json.loads((root / 'SOURCE_FREEZE.json').read_text())
    for artifact in frozen['artifacts']:
        assert identity(root / artifact['path']) == {k: artifact[k] for k in ('bytes', 'sha256')}
    assert identity(args.train_targets) == plan['train_target']
    assert not args.out.exists(), 'new run directory required'
    args.out.mkdir(parents=True)
    (args.out / 'models').mkdir()
    (args.out / 'source').mkdir()
    for name in ('bridge.py', 'PLAN.json', 'SOURCE_FREEZE.json'):
        shutil.copyfile(root / name, args.out / 'source' / name)
    manifest = json.loads((args.selection / 'SELECTION_MANIFEST.json').read_text())
    inputs = {}
    for split in plan['evaluation']['splits']:
        name = f'actor_inputs/INPUTS_{split}.json'
        expected = next(a for a in manifest['artifacts'] if a['name'] == name)
        assert identity(args.selection / name) == {k: expected[k] for k in ('bytes', 'sha256')}
        inputs[split] = json.loads((args.selection / name).read_text())['packets']
        assert len(inputs[split]) == 32
    train_data = json.loads(args.train_targets.read_text())
    labels = {p['packet_index']: p['target_text'] for p in train_data['packets']}
    topologies = [Topology(p['damaged_text']) for p in inputs['train']]
    targets = [labels[p['packet_index']] for p in inputs['train']]
    for topology, target in zip(topologies, targets):
        topology.target_tokens(target)
    save(args.out / 'INPUTS.json', inputs)
    started = datetime.now(ZoneInfo('America/New_York')).isoformat()
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    initial = initial_logits(targets, concentration=plan['initialization']['concentration'])
    training = {'started_at': started, 'source_freeze': identity(root / 'SOURCE_FREEZE.json'),
                'train_target': identity(args.train_targets), 'parameters': int(initial.size),
                'environment': {'python': platform.python_version(), 'numpy': np.__version__,
                                'blas_threads': os.environ.get('OPENBLAS_NUM_THREADS')}, 'arms': {}}
    rows = []
    for arm in plan['arms']:
        wall, cpu = time.perf_counter(), time.process_time()
        if arm == 'initial':
            theta, trace, value = initial.copy(), [], None
        else:
            config = plan['training']
            theta, trace, value = fit(initial, topologies, targets, arm,
                                     config['steps'], config['learning_rate'], config['risk_aversion'])
        elapsed, cpu_used = time.perf_counter() - wall, time.process_time() - cpu
        checkpoint = args.out / 'models' / f'{arm}.npz'
        np.savez_compressed(checkpoint, logits=theta)
        training['arms'][arm] = {'trace': trace, 'post_update_loss': value,
                                'wall_seconds': elapsed, 'cpu_seconds': cpu_used,
                                'checkpoint': identity(checkpoint),
                                'changed_parameters': int(np.count_nonzero(theta != initial))}
        save(args.out / 'TRAINING.json', training)
        print(json.dumps({'arm': arm, 'trained': True, 'wall_seconds': elapsed}), flush=True)
        prob = probabilities(theta)
        for split_number, (split, packets) in enumerate(inputs.items()):
            for packet in packets:
                topology = Topology(packet['damaged_text'])
                for mode in plan['generation']['modes']:
                    seeds = [0] if mode == 'map' else plan['generation']['sample_seeds']
                    for raw_seed in seeds:
                        seed = raw_seed + 10000 * split_number + 100 * packet['packet_index']
                        wall, cpu = time.perf_counter(), time.process_time()
                        text = generate(prob, topology, mode, seed)
                        rows.append({'arm': arm, 'split': split, 'packet_index': packet['packet_index'],
                                     'mode': mode, 'seed': seed, 'text': text,
                                     'input_sha256': packet['input_sha256'],
                                     'wall_seconds': time.perf_counter() - wall,
                                     'cpu_seconds': time.process_time() - cpu})
        save(args.out / 'OUTPUTS.json', {'schema': 'hepta.ndu.bridge-outputs.v1', 'rows': rows})
    training['total_wall_seconds'] = time.perf_counter() - start_wall
    training['total_cpu_seconds'] = time.process_time() - start_cpu
    training['finished_at'] = datetime.now(ZoneInfo('America/New_York')).isoformat()
    training['calibration_or_test_labels_opened'] = False
    save(args.out / 'TRAINING.json', training)
    names = ['INPUTS.json', 'OUTPUTS.json', 'TRAINING.json'] + [f'models/{arm}.npz' for arm in plan['arms']]
    names += ['source/bridge.py', 'source/PLAN.json', 'source/SOURCE_FREEZE.json']
    save(args.out / 'FIXED_BEFORE_SCORING.json', {
        'schema': 'hepta.ndu.bridge-predictions-fixed.v1', 'created_at': training['finished_at'],
        'source_freeze': identity(root / 'SOURCE_FREEZE.json'),
        'artifacts': [{'path': name, **identity(args.out / name)} for name in names],
        'output_rows': len(rows), 'calibration_or_test_labels_opened': False})
    print(json.dumps({'completed': True, 'output_rows': len(rows),
                      'wall_seconds': training['total_wall_seconds']}), flush=True)


if __name__ == '__main__':
    main()
