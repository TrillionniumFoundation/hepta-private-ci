"""Frozen, bounded experiment on exact anchor preservation and lost capacity."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True
import numpy as np
import scipy
import sklearn
from sklearn.datasets import load_digits
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_info, threadpool_limits

import controls
import protected
from protected import kernels

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_sha(value):
    value = np.ascontiguousarray(value)
    return hashlib.sha256(str(value.dtype).encode() + str(value.shape).encode()
                          + value.tobytes()).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def append(path, value):
    with path.open('a') as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + '\n')


def maps_for(case):
    rng = np.random.default_rng(case['seed'])
    d, r = case['d'], case['r']
    initial = rng.uniform(-1/8, 1/8, (64, d))
    return initial, [rng.uniform(-1/np.sqrt(d), 1/np.sqrt(d), (d, r)) for _ in range(2)]


def anchor_order(indices, labels):
    by_class = [indices[labels[indices] == label].tolist() for label in range(5)]
    return np.asarray([rows[i] for i in range(max(map(len, by_class)))
                       for rows in by_class if i < len(rows)], dtype=np.int64)


def accuracy(scores, labels, selected):
    return {'correct': int(np.sum(scores[selected].argmax(1) == labels[selected])),
            'count': int(np.sum(selected))}


def experiment(output, protocol):
    for kind in ['split', 'kernel']:
        if sha(ROOT / protocol[kind + '_path']) != protocol[kind + '_sha256']:
            raise ValueError('declared upstream identity mismatch: ' + kind)
    frozen = json.loads((HERE / 'FREEZE.json').read_text())
    actual = {path: sha(ROOT / path) for path in frozen['files']}
    if actual != frozen['files']:
        raise ValueError('frozen source or input identity changed before execution')
    dump(output / 'run_lock.json', {'sources': actual, 'freeze_sha256': sha(HERE / 'FREEZE.json'),
        'python': sys.version, 'platform': platform.platform(), 'numpy': np.__version__,
        'scipy': scipy.__version__, 'sklearn': sklearn.__version__, 'threads': threadpool_info()})
    checks, arrays = controls.run(protocol['rank_floor'], protocol['control_tolerance'])
    dump(output / 'controls.json', checks)
    np.savez_compressed(output / 'control_arrays.npz', **arrays)
    if not checks['all_pass']:
        raise AssertionError('a frozen tiny control failed')
    split = json.loads((ROOT / protocol['split_path']).read_text())
    x, labels = load_digits(return_X_y=True)
    if array_sha(x) != split['x_sha256'] or array_sha(labels) != split['y_sha256']:
        raise ValueError('dataset identity differs from original sealed digits split')
    train, test = np.asarray(split['train']), np.asarray(split['test'])
    old, new = train[labels[train] < 5], train[labels[train] >= 5]
    scaler = StandardScaler().fit(x[old])
    transformed = scaler.transform(x)
    targets = np.eye(10)[labels]
    ordered = anchor_order(old, labels)
    np.savez_compressed(output / 'data.npz', x=x, labels=labels, train_ids=train, test_ids=test,
        old_ids=old, new_ids=new, anchor_order=ordered, scaler_mean=scaler.mean_, scaler_scale=scaler.scale_)
    results, predictions = [], {'labels': labels[test], 'test_ids': test}
    for case in protocol['cases']:
        initial, maps = maps_for(case)
        name = f'seed{case["seed"]}_d{case["d"]}_r{case["r"]}'
        base_hidden = np.tanh(transformed[old] @ initial)
        base_head = kernels.ridge(base_hidden, targets[old], case['lambda'])
        base_test = np.tanh(transformed[test] @ initial) @ base_head
        predictions[name + '_base'] = base_test
        for count in case['anchor_counts']:
            case_name = name + f'_anchors{count}'
            anchors = ordered[:count]
            started_wall, started_cpu = time.perf_counter(), time.process_time()
            model = protected.fit(transformed[new], targets[new], transformed[anchors],
                initial, maps, base_head, case['lambda'], case['gamma'], protocol['rank_floor'])
            costs = {'wall_seconds': time.perf_counter() - started_wall,
                     'cpu_seconds': time.process_time() - started_cpu}
            scores = kernels.forward(transformed[test], initial, maps, model)
            predictions[case_name] = scores
            bundle = {'head': model['head'], 'base_head': base_head, 'initial_map': initial,
                'map_0': maps[0], 'map_1': maps[1], 'anchor_ids': anchors,
                'scaler_mean': scaler.mean_, 'scaler_scale': scaler.scale_,
                'anchor_base_scores': model['anchor_base_scores'], 'anchor_scores': model['anchor_scores']}
            for i, layer in enumerate(model['layers']):
                bundle[f'left_{i}'], bundle[f'u_{i}'] = layer['left'], layer['u']
            np.savez_compressed(output / (case_name + '.npz'), **bundle)
            anchor_error = float(np.max(np.abs(model['anchor_scores'] - model['anchor_base_scores']), initial=0))
            head_change = float(np.linalg.norm(model['head'] - base_head))
            residual_norms = [float(np.linalg.norm(kernels.materialize(layer))) for layer in model['layers']]
            full_protection = count >= case['d']
            same_as_base = float(np.max(np.abs(scores - base_test)))
            row = {'name': case_name, 'case': case, 'anchor_count': count, 'fit_cost': costs,
                'head_nullities': [info['nullity'] for info in model['head_protection']],
                'residual_nullities': [layer['protection']['nullity'] for layer in model['layers']],
                'head_protection': model['head_protection'],
                'residual_protection': [layer['protection'] for layer in model['layers']],
                'retention_by_layer': model['retention_by_layer'], 'anchor_max_absolute': anchor_error,
                'head_change_frobenius': head_change, 'residual_omega_frobenius': residual_norms,
                'test_change_from_base_max_absolute': same_as_base,
                'old_test_base': accuracy(base_test, labels[test], labels[test] < 5),
                'old_test_after': accuracy(scores, labels[test], labels[test] < 5),
                'new_test_base': accuracy(base_test, labels[test], labels[test] >= 5),
                'new_test_after': accuracy(scores, labels[test], labels[test] >= 5),
                'anchor_correct_before': int(np.sum(model['anchor_base_scores'].argmax(1) == labels[anchors])),
                'anchor_correct_after': int(np.sum(model['anchor_scores'].argmax(1) == labels[anchors])),
                'checkpoint_sha256': sha(output / (case_name + '.npz')),
                'pass': anchor_error <= protocol['retention_tolerance'] and
                    all(check['hidden_max_absolute'] <= protocol['retention_tolerance']
                        and check['score_max_absolute'] <= protocol['retention_tolerance']
                        for check in model['retention_by_layer']) and
                    (not full_protection or (head_change == 0 and max(residual_norms) == 0
                                            and same_as_base == 0))}
            results.append(row)
            append(output / 'observations.jsonl', row)
            print(json.dumps({'case': case_name, 'pass': row['pass'], 'anchor_drift': anchor_error,
                              'old': row['old_test_after'], 'new': row['new_test_after']}), flush=True)
            if not row['pass']:
                np.savez_compressed(output / 'predictions_partial.npz', **predictions)
                raise AssertionError('a frozen protection or full-capacity check failed')
    np.savez_compressed(output / 'predictions.npz', **predictions)
    unchanged = actual == {path: sha(ROOT / path) for path in frozen['files']}
    report = {'schema': 'protected-analytic-study.v1', 'cases': results,
        'all_pass': all(row['pass'] for row in results) and checks['all_pass'] and unchanged,
        'sources_unchanged': unchanged, 'controls_all_pass': checks['all_pass'],
        'dataset_rows': len(labels), 'old_train_rows': len(old), 'new_train_rows': len(new),
        'test_rows': len(test), 'selection': 'none; all fixed anchor counts retained',
        'protocol_sha256': sha(HERE / 'PROTOCOL.json'), 'data_sha256': sha(output / 'data.npz'),
        'predictions_sha256': sha(output / 'predictions.npz')}
    dump(output / 'report.json', report)
    if not report['all_pass']:
        raise AssertionError('source or output qualification failed')
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    wall, cpu = time.perf_counter(), time.process_time()
    result = {'status': 'failed', 'exit_code': 1}
    try:
        with threadpool_limits(limits=1):
            report = experiment(args.output, protocol)
        result = {'status': 'completed', 'exit_code': 0, 'cases': len(report['cases'])}
    except Exception as exc:
        result.update({'error': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()})
        dump(args.output / 'failure.json', result)
    finally:
        result.update({'wall_seconds': time.perf_counter() - wall, 'cpu_seconds': time.process_time() - cpu})
        dump(args.output / 'execution.json', result)
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
