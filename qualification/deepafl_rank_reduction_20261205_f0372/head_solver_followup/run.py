"""Frozen, balanced four-arm ridge fairness followup. Offline single-thread CPU."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import time
import traceback
import warnings

import numpy as np
import scipy
import sklearn
from sklearn.datasets import load_digits
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_info, threadpool_limits

from fit import finite, fit_model, hidden_forward, ridge

HERE = Path(__file__).resolve().parent
PRIMARY = HERE.parent


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def append(path, value):
    with path.open('a') as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + '\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_sha(value):
    value = np.ascontiguousarray(value)
    return hashlib.sha256(str(value.dtype).encode() + str(value.shape).encode() + value.tobytes()).hexdigest()


def error_record(exc):
    return {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}


def difference(a, b, tolerance):
    finite(a, b)
    if a.shape != b.shape:
        raise ValueError('comparison shape mismatch')
    delta = a - b
    relative = float(np.linalg.norm(delta) / max(1.0, np.linalg.norm(a), np.linalg.norm(b)))
    absolute = float(np.max(np.abs(delta)))
    return {'relative_frobenius': relative, 'max_absolute': absolute,
            'pass': relative <= tolerance['relative_frobenius'] and absolute <= tolerance['max_absolute']}


def maps_for(case):
    rng = np.random.default_rng(case['seed'])
    d, r = case['d'], case['r']
    initial = rng.uniform(-1/8, 1/8, (64, d))
    maps = [rng.uniform(-1/np.sqrt(d), 1/np.sqrt(d), (d, r)) for _ in range(2)]
    return initial, maps


def load_reference(case, primary_case, train_x, scaler, initial, maps, kernel):
    path = PRIMARY / 'results' / (primary_case['name'] + '_reduced.npz')
    with np.load(path, allow_pickle=False) as z:
        recipe = json.loads(str(z['map_recipe_json']))
        if recipe['case'] != case or recipe['map_hashes'] != [array_sha(x) for x in [initial, *maps]]:
            raise ValueError('primary map recipe mismatch')
        if not np.array_equal(scaler.mean_, z['scaler_mean']) or not np.array_equal(scaler.scale_, z['scaler_scale']):
            raise ValueError('primary train scaler mismatch')
        model = {'head': z['head'].copy(), 'layers': [
            {'kind': 'reduced', 'left': z[f'left{i}'].copy(), 'u': z[f'u{i}'].copy()} for i in range(2)]}
    model['training_hidden'] = hidden_forward(train_x, initial, maps, model)
    hashes = {'head': array_sha(model['head']), 'training_hidden': array_sha(model['training_hidden']),
              'omega': [array_sha(kernel.materialize(layer)) for layer in model['layers']]}
    if hashes != primary_case['model_hashes']['reduced']:
        raise ValueError('decoded primary model or training hidden does not match sealed hashes')
    return model, hashes


def compare_model(model, reference, scores, primary_scores, labels, kernel, tolerance):
    components = {f'omega{i}': difference(kernel.materialize(a), kernel.materialize(b), tolerance)
                  for i, (a, b) in enumerate(zip(model['layers'], reference['layers']))}
    components.update({key: difference(model[key], reference[key], tolerance)
                       for key in ('head', 'training_hidden')})
    score_checks = {key: difference(scores, value, tolerance) for key, value in primary_scores.items()}
    prediction_differences = {key: int(np.sum(scores.argmax(1) != value.argmax(1)))
                             for key, value in primary_scores.items()}
    return {'components_vs_primary_reduced': components, 'scores_vs_primary': score_checks,
            'prediction_disagreements_vs_primary': prediction_differences,
            'correct_of_360': int(np.sum(scores.argmax(1) == labels)),
            'pass': all(x['pass'] for x in [*components.values(), *score_checks.values()])
                    and all(n <= tolerance['prediction_disagreements'] for n in prediction_differences.values())}


def controls(output, tolerance):
    rng = np.random.default_rng(20261206)
    h, y = rng.normal(size=(7, 5)), rng.normal(size=(7, 3))
    ordinary = [('ordinary', h, y), ('zero_hidden', np.zeros_like(h), y),
                ('rank_deficient', np.column_stack([h[:, 0]] * 5), y),
                ('noncontiguous', h[:, ::-1], y[:, ::-1])]
    bad_h, bad_y = h.copy(), y.copy()
    bad_h[0, 0], bad_y[0, 0] = np.nan, np.inf
    invalid = [(f'lambda_{label}', h, y, value) for label, value in
               [('zero', 0.0), ('negative', -1.0), ('nan', np.nan), ('infinity', np.inf)]]
    invalid += [('hidden_nan', bad_h, y, 10.0), ('targets_infinity', h, bad_y, 10.0),
                ('wrong_shape', h, y[:-1], 10.0), ('float32', h.astype(np.float32), y, 10.0),
                ('finite_overflow', np.full((2, 2), 1e200), np.ones((2, 1)), 10.0)]
    rows = []
    for method in ('lu', 'cholesky'):
        for name, hidden, targets in ordinary:
            row = {'case': name, 'method': method, 'costs': []}
            try:
                actual = ridge(hidden, targets, 10.0, method, row['costs'], -1)
                expected = np.linalg.solve(hidden.T @ hidden + 10.0*np.eye(hidden.shape[1]), hidden.T @ targets)
                row['comparison'] = difference(actual, expected, tolerance)
                row['pass'] = row['comparison']['pass']
            except Exception as exc:
                row.update(error=error_record(exc), **{'pass': False})
            rows.append(row)
        for name, hidden, targets, lam in invalid:
            row = {'case': name, 'method': method, 'costs': [], 'expected_refusal': True}
            try:
                ridge(hidden, targets, lam, method, row['costs'], -1)
                row['pass'] = False
            except (ValueError, FloatingPointError) as exc:
                row.update(error=error_record(exc), **{'pass': True})
            except Exception as exc:
                row.update(error=error_record(exc), **{'pass': False})
            rows.append(row)
    report = {'cases': rows, 'all_pass': all(row['pass'] for row in rows), 'case_count': len(rows)}
    dump(output / 'controls.json', report)
    return report


def summarize(name, case, rows, arms, contrasts):
    measured = [row for row in rows if not row['warmup']]
    failures = [{'block': row['block'], 'arm': arm, 'observation': value}
                for row in rows for arm, value in row['arms'].items()
                if 'error' in value or 'comparison_error' in value or not value.get('equivalence', {}).get('pass', False)]
    result = {'name': name, 'case': case, 'measured_blocks': len(measured), 'failures': failures,
              'all_equivalence_checks_pass': not failures}
    # Raw timings survive all failures; speed summaries require complete valid cases.
    if failures:
        return result
    for clock in ('wall_seconds', 'cpu_seconds'):
        medians = {arm: statistics.median(row['arms'][arm]['timing'][clock] for row in measured) for arm in arms}
        comparisons = {label: {'ratio_of_medians': medians[a]/medians[b],
                              'median_paired_ratio': statistics.median(
                                  row['arms'][a]['timing'][clock]/row['arms'][b]['timing'][clock] for row in measured)}
                       for label, (a, b) in contrasts.items()}
        phase_medians = {}
        for arm in arms:
            phases = sorted({x['phase'] for row in measured for x in row['arms'][arm]['component_costs']})
            phase_medians[arm] = {phase: statistics.median(sum(x[clock] for x in row['arms'][arm]['component_costs']
                                    if x['phase'] == phase) for row in measured) for phase in phases}
        result[clock] = {'medians': medians, 'contrasts': comparisons, 'phase_medians': phase_medians}
    result['correct_of_360'] = {arm: rows[-1]['arms'][arm]['equivalence']['correct_of_360'] for arm in arms}
    return result


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter(), time.process_time()
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    freeze = json.loads((HERE / 'FREEZE.json').read_text())
    for name, digest in freeze['source_and_protocol_sha256'].items():
        if sha(HERE / name) != digest:
            raise ValueError('followup freeze mismatch: ' + name)
    for name, digest in protocol['input_sha256'].items():
        if sha(HERE / name) != digest:
            raise ValueError('primary input hash mismatch: ' + name)
    spec = importlib.util.spec_from_file_location('frozen_rank_kernels', PRIMARY / 'kernels.py')
    kernel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kernel)
    lock = {'freeze_sha256': sha(HERE / 'FREEZE.json'), 'protocol_sha256': sha(HERE / 'PROTOCOL.json'),
            'source_and_protocol_sha256': freeze['source_and_protocol_sha256'], 'input_sha256': protocol['input_sha256'],
            'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
            'sklearn': sklearn.__version__, 'platform': platform.platform(), 'threadpools': threadpool_info(),
            'cpu_affinity': sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
            'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=HERE, text=True).strip(),
            'test_data_reused_for_implementation_equivalence_only': True}
    dump(output / 'run_lock.json', lock)
    checks = controls(output, protocol['equivalence_threshold'])
    old = PRIMARY.parent / 'deepafl_residual_20261205_f0372/results'
    split = json.loads((old / 'split.json').read_text())
    x, labels = load_digits(return_X_y=True)
    if array_sha(x) != split['x_sha256'] or array_sha(labels) != split['y_sha256']:
        raise ValueError('dataset hash mismatch')
    train, test = np.asarray(split['train']), np.asarray(split['test'])
    scaler = StandardScaler().fit(x[train])
    train_x, test_x = scaler.transform(x[train]), scaler.transform(x[test])
    y = np.eye(10)[labels[train]]
    primary = json.loads((PRIMARY / 'results/report.json').read_text())
    primary_cases = {c['name']: c for c in primary['digits_cases']}
    with np.load(PRIMARY / 'results/predictions.npz', allow_pickle=False) as z:
        primary_predictions = {key: z[key].copy() for key in z.files}
    if not np.array_equal(primary_predictions['labels'], labels[test]):
        raise ValueError('heldout label mismatch')
    arms, tolerance = protocol['arms'], protocol['equivalence_threshold']
    results, predictions = [], {'labels': labels[test]}
    for case in protocol['cases']:
        name = f'seed{case["seed"]}_d{case["d"]}_r{case["r"]}'
        initial, maps = maps_for(case)
        reference, reference_hashes = load_reference(case, primary_cases[name], train_x, scaler, initial, maps, kernel)
        primary_scores = {arm: primary_predictions[name + '_' + arm] for arm in ('dense', 'reduced')}
        rows = []
        for block, order in enumerate([protocol['warmup_order'], *protocol['measured_orders']], start=-1):
            row = {'case': name, 'block': block, 'warmup': block < 0, 'order': order, 'arms': {}}
            models = {}
            for arm in order:
                item = {'component_costs': []}
                with warnings.catch_warnings(record=True) as captured:
                    warnings.simplefilter('always')
                    wall, cpu = time.perf_counter(), time.process_time()
                    try:
                        models[arm] = fit_model(train_x, y, initial, maps, case['lambda'], case['gamma'],
                            arms[arm]['residual'], arms[arm]['head'], kernel, item['component_costs'])
                    except Exception as exc:
                        item['error'] = error_record(exc)
                    finally:
                        item['timing'] = {'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu}
                    item['warnings'] = [str(value.message) for value in captured]
                row['arms'][arm] = item
            for arm, model in models.items():
                item = row['arms'][arm]
                try:
                    scores = hidden_forward(test_x, initial, maps, model) @ model['head']
                    item['equivalence'] = compare_model(model, reference, scores, primary_scores, labels[test], kernel, tolerance)
                    item['model_hashes'] = {'head': array_sha(model['head']), 'training_hidden': array_sha(model['training_hidden']),
                        'omega': [array_sha(kernel.materialize(layer)) for layer in model['layers']], 'scores': array_sha(scores)}
                    if item['warnings']:
                        item['equivalence']['pass'] = False
                        item['equivalence']['warnings_disqualify_speed_claim'] = True
                    if block == len(protocol['measured_orders']) - 1:
                        predictions[name + '_' + arm] = scores
                except Exception as exc:
                    item['comparison_error'] = error_record(exc)
            rows.append(row)
            append(output / 'observations.jsonl', row)
        result = summarize(name, case, rows, arms, protocol['contrasts'])
        result.update(map_recipe={'generator': 'numpy.default_rng.PCG64', 'seed': case['seed'], 'numpy_version': np.__version__,
            'decoder': 'run.py:maps_for', 'map_hashes': [array_sha(v) for v in [initial, *maps]]},
            primary_reference_hashes=reference_hashes,
            primary_checkpoint_sha256=primary_cases[name]['checkpoint_sha256'])
        results.append(result)
        dump(output / 'progress.json', results)
        print(json.dumps({'phase': 'case_complete', 'name': name, 'all_equivalence_checks_pass': result['all_equivalence_checks_pass'],
                          'medians': result.get('wall_seconds', {}).get('medians')}), flush=True)
    np.savez_compressed(output / 'predictions.npz', **predictions)
    unchanged = all(sha(HERE / name) == digest for name, digest in protocol['input_sha256'].items())
    source_unchanged = all(sha(HERE / name) == digest for name, digest in freeze['source_and_protocol_sha256'].items())
    report = {'schema': 'deepafl.head-solver-followup.results.v1', 'cases': results,
              'controls_all_pass': checks['all_pass'], 'controls_sha256': sha(output / 'controls.json'),
              'primary_inputs_unchanged': unchanged, 'frozen_sources_unchanged': source_unchanged,
              'all_equivalence_checks_pass': checks['all_pass'] and unchanged and source_unchanged
                                            and all(c['all_equivalence_checks_pass'] for c in results),
              'observations_sha256': sha(output / 'observations.jsonl'), 'predictions_sha256': sha(output / 'predictions.npz'),
              'run_lock_sha256': sha(output / 'run_lock.json'),
              'total_process_cost': {'wall_seconds': time.perf_counter()-started[0], 'cpu_seconds': time.process_time()-started[1]},
              'parameter_storage': 'all per-call parameter/hidden/score hashes and numeric comparisons retained; deterministic models regenerated from fixed inputs and code; final scores saved, maps and hidden arrays not duplicated',
              'limitations': protocol['limitations']}
    dump(output / 'report.json', report)
    print(json.dumps({'phase': 'complete', 'all_equivalence_checks_pass': report['all_equivalence_checks_pass'],
                      'total_process_cost': report['total_process_cost']}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    existed = args.output.exists()
    with threadpool_limits(limits=1):
        try:
            run(args.output)
        except Exception as exc:
            if not existed and args.output.is_dir():
                dump(args.output / 'fatal.json', error_record(exc))
            raise
