"""One persistent vocabulary shard; exactly three frozen coefficient probes."""

import os
import time

ENTRY_WALL, ENTRY_CPU = time.perf_counter(), time.process_time()
for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    if os.environ.get(variable) != '1':
        raise RuntimeError('owner must start with one BLAS thread')

import argparse
import json
from pathlib import Path
import sys
import traceback

import numpy as np

from field_core import (canonical, coefficient_at, digest_bytes, digest_file,
                        runtime_info, save_json, source_contract)
from wire import Channel


def run(args):
    root = Path(__file__).resolve().parent
    model = json.loads(Path(args.model).read_text())
    claimed_id = model.pop('model_id')
    if digest_bytes(canonical(model)) != claimed_id:
        raise ValueError('model descriptor identity mismatch')
    model['model_id'] = claimed_id
    protocol = source_contract(root, model['protocol_sha256'])
    shard_spec = model['shards'][args.owner]
    if digest_file(args.shard) != shard_spec['sha256']:
        raise ValueError('shard file identity mismatch')
    with np.load(args.shard, allow_pickle=False) as archive:
        data = {key: archive[key] for key in archive.files}
    if set(data) != set(shard_spec['arrays']):
        raise ValueError('shard field set mismatch')
    for key, spec in shard_spec['arrays'].items():
        if list(data[key].shape) != spec['shape'] or data[key].dtype.str != spec['dtype']:
            raise ValueError('shard shape/dtype mismatch: ' + key)
    runtime = runtime_info(1)
    q0 = np.exp(data['parent_lp'])
    channel = Channel(sys.stdin.fileno(), sys.stdout.fileno(), model['model_id'], args.owner,
                      Path(args.model).parent / ('owner_%d_wire.jsonl' % args.owner))
    channel.send('ready', -1, details={'runtime': runtime, 'shard_sha256': shard_spec['sha256'],
                                     'startup_wall_seconds': time.perf_counter() - ENTRY_WALL,
                                     'startup_cpu_seconds': time.process_time() - ENTRY_CPU})
    lo, hi = shard_spec['bounds']
    selected = (data['labels'] >= lo) & (data['labels'] < hi)
    selected_rows = np.where(selected)[0]
    local_labels = data['labels'][selected] - lo
    kernel_cpu, kernel_wall, phase_metrics = 0.0, 0.0, []
    for probe, alpha in enumerate(protocol['probes']):
        details, _ = channel.receive('start_probe', probe)
        if details != {'alpha': alpha}:
            raise ValueError('unregistered coefficient probe')
        wall, cpu = time.perf_counter(), time.process_time()
        matrix = coefficient_at(data['matrix'], alpha)
        logits = data['base'].astype(np.float64) + data['phi'] @ matrix.T
        local_max = logits.max(axis=1)
        metrics = [{'phase': 'logits_max', 'wall_seconds': time.perf_counter() - wall,
                    'cpu_seconds': time.process_time() - cpu}]
        channel.send('local_max', probe, local_max, category='normalization')
        _, maximum = channel.receive('global_max', probe, (96,))
        if np.any(maximum < local_max):
            raise ValueError('global maximum below local maximum')
        wall, cpu = time.perf_counter(), time.process_time()
        exponent = np.exp(logits - maximum[:, None])
        local_sum = exponent.sum(axis=1)
        metrics.append({'phase': 'exp_sum', 'wall_seconds': time.perf_counter() - wall,
                        'cpu_seconds': time.process_time() - cpu})
        channel.send('local_sum', probe, local_sum, category='normalization')
        _, total = channel.receive('global_sum', probe, (96,))
        if np.any(total < local_sum) or np.any(total <= 0):
            raise ValueError('invalid global exponential sum')
        wall, cpu = time.perf_counter(), time.process_time()
        lp = logits - (maximum + np.log(total))[:, None]
        ce = -float(data['weight'][selected_rows] @ lp[selected_rows, local_labels])
        kl = float(data['weight'][64:] @ np.sum(q0 * (data['parent_lp'] - lp[64:]), axis=1))
        regularizer = float(protocol['mu'] * np.sum(matrix * matrix) / 2)
        exponent /= total[:, None]
        exponent[selected_rows, local_labels] -= 1
        exponent[64:] -= q0
        gradient = protocol['mu'] * matrix + (exponent * data['weight'][:, None]).T @ data['phi']
        components = {'ce': ce, 'protection_kl': kl, 'regularizer': regularizer,
                      'objective': ce + kl + regularizer,
                      'gradient_norm_squared': float(np.sum(gradient * gradient))}
        metrics.append({'phase': 'gradient_objective', 'wall_seconds': time.perf_counter() - wall,
                        'cpu_seconds': time.process_time() - cpu})
        kernel_wall += sum(item['wall_seconds'] for item in metrics)
        kernel_cpu += sum(item['cpu_seconds'] for item in metrics)
        phase_metrics.append(metrics)
        channel.send('components', probe, details={'components': components, 'phases': metrics})
        channel.receive('audit_gradient', probe)
        channel.send('gradient', probe, gradient, category='gradient_audit')
        del logits, exponent, lp, gradient, matrix
    channel.receive('stop', 3)
    channel.send('bye', 3, details={'pid': os.getpid(), 'kernel_calls': 3,
                                  'kernel_cpu_seconds': kernel_cpu, 'kernel_wall_seconds': kernel_wall,
                                  'process_wall_before_bye_seconds': time.perf_counter() - ENTRY_WALL,
                                  'process_cpu_before_bye_seconds': time.process_time() - ENTRY_CPU,
                                  'runtime': runtime_info(1), 'phase_metrics': phase_metrics})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', required=True)
    parser.add_argument('--shard', required=True)
    parser.add_argument('--owner', required=True, type=int, choices=(0, 1))
    arguments = parser.parse_args()
    try:
        run(arguments)
    except Exception as exc:
        save_json(Path(arguments.model).parent / ('owner_%d_FAILURE.json' % arguments.owner),
                  {'error': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()})
        raise
