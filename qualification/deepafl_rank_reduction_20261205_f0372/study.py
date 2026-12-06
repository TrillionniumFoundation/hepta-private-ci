"""Frozen paired timing and equivalence study for the exact reduced solver."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import time
import traceback

import numpy as np
import scipy
import sklearn
from sklearn.datasets import load_digits
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_info, threadpool_limits

from controls import run_controls
from kernels import certificate, compile_folded_two_layer, dense_update, fit_model
from kernels import forward, forward_folded, materialize, reduced_update
from kernels import stored_parameters, timed

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'deepafl_residual_20261205_f0372' / 'results'
PROTOCOL = json.loads((HERE / 'PROTOCOL.json').read_text())


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + '\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_sha(array):
    a = np.ascontiguousarray(array)
    return hashlib.sha256(str(a.dtype).encode() + str(a.shape).encode() + a.tobytes()).hexdigest()


def difference(a, b):
    delta = a - b
    rel = float(np.linalg.norm(delta) / max(1.0, np.linalg.norm(a), np.linalg.norm(b)))
    absolute = float(np.max(np.abs(delta)))
    tol = PROTOCOL['equivalence_threshold']
    return {'relative_frobenius': rel, 'max_absolute': absolute,
            'within_frozen_tolerance': rel <= tol['relative_frobenius'] and absolute <= tol['max_absolute']}


def append(path, value):
    with path.open('a') as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + '\n')


def paired(output, category, name, functions, compare):
    measured, models, failures = [], {}, []
    for pair in range(-PROTOCOL['warmup_pairs'], PROTOCOL['measured_pairs']):
        order = ['dense', 'reduced'] if pair < 0 or pair % 2 == 0 else ['reduced', 'dense']
        item = {'category': category, 'name': name, 'pair': pair,
                'warmup': pair < 0, 'order': order, 'timings': {}}
        models = {}
        for arm in order:
            wall, cpu = time.perf_counter(), time.process_time()
            try:
                models[arm] = functions[arm]()
            except Exception as exc:
                item.setdefault('errors', {})[arm] = {'type': type(exc).__name__, 'message': str(exc),
                                                     'traceback': traceback.format_exc()}
            finally:
                item['timings'][arm] = {'wall_seconds': time.perf_counter()-wall,
                                        'cpu_seconds': time.process_time()-cpu}
        if len(models) == 2:
            try:
                item['equivalence'] = compare(models['dense'], models['reduced'])
                if not item['equivalence']['pass']:
                    failures.append({'pair': pair, 'equivalence': item['equivalence']})
            except Exception as exc:
                item['comparison_error'] = {'type': type(exc).__name__, 'message': str(exc),
                                             'traceback': traceback.format_exc()}
                failures.append({'pair': pair, 'comparison_error': item['comparison_error']})
        else:
            failures.append({'pair': pair, 'errors': item.get('errors', {})})
        if category == 'digits_full_analytic_fit':
            item['component_costs'] = {arm: model['component_costs'] for arm, model in models.items()}
        append(output / 'observations.jsonl', item)
        if pair >= 0:
            measured.append(item)
    summary = {'name': name, 'category': category, 'observations': len(measured), 'failures': failures}
    if all('errors' not in p and 'comparison_error' not in p for p in measured):
        for clock in ['wall_seconds', 'cpu_seconds']:
            medians = {arm: statistics.median(p['timings'][arm][clock] for p in measured)
                       for arm in ['dense', 'reduced']}
            summary[clock] = {'medians': medians, 'ratio_of_medians': medians['dense']/medians['reduced'],
                              'median_paired_ratio': statistics.median(
                                  p['timings']['dense'][clock]/p['timings']['reduced'][clock] for p in measured)}
    return summary, models


def compare_layers(a, b):
    omega = difference(materialize(a), materialize(b))
    delta = difference(a['delta'], b['delta'])
    return {'omega': omega, 'feature_increment': delta,
            'pass': omega['within_frozen_tolerance'] and delta['within_frozen_tolerance']}


def kernel_cases(output):
    results = []
    for case in PROTOCOL['kernel_grid']:
        n, r, d, c = [case[key] for key in ['n', 'r', 'd', 'c']]
        rng = np.random.default_rng(case['seed'])
        f, residual = rng.normal(size=(n, r)), rng.normal(size=(n, c))
        w = rng.normal(size=(d, c)) / np.sqrt(d)
        args = (f, residual, w, case['gamma'])
        name = f'n{n}_r{r}_d{d}_c{c}'
        result, models = paired(output, 'kernel_and_feature_update', name,
                                {'dense': lambda: dense_update(*args),
                                 'reduced': lambda: reduced_update(*args)}, compare_layers)
        result['case'] = case
        result['input_hashes'] = {key: array_sha(value) for key, value in
                                  [('F', f), ('R', residual), ('W', w)]}
        def dense_output(solve):
            layer = solve(*args)
            layer['materialized_omega'] = materialize(layer)
            return layer
        result['dense_output_profile'], _ = paired(output, 'kernel_feature_and_dense_omega_output', name,
            {'dense': lambda: dense_output(dense_update), 'reduced': lambda: dense_output(reduced_update)}, compare_layers)
        if len(models) == 2:
            result['certificates'] = {arm: certificate(*args, model) for arm, model in models.items()}
            result['residual_parameters'] = {arm: stored_parameters(model) for arm, model in models.items()}
        results.append(result)
        print(json.dumps({'phase': 'kernel_done', 'name': name,
                          'ratio': result.get('wall_seconds', {}).get('ratio_of_medians'),
                          'failed_pairs': len(result['failures'])}), flush=True)
    return results


def compare_models(a, b):
    deltas = [difference(materialize(x), materialize(y)) for x, y in zip(a['layers'], b['layers'])]
    deltas += [difference(a['head'], b['head']), difference(a['training_hidden'], b['training_hidden'])]
    return {'components': deltas, 'pass': all(x['within_frozen_tolerance'] for x in deltas)}


def maps_for(case):
    rng = np.random.default_rng(case['seed'])
    d, r = case['d'], case['r']
    initial = rng.uniform(-1/8, 1/8, (64, d))
    maps = [rng.uniform(-1/np.sqrt(d), 1/np.sqrt(d), (d, r)) for _ in range(2)]
    return initial, maps


def model_hashes(model):
    return {'omega': [array_sha(materialize(layer)) for layer in model['layers']],
            'head': array_sha(model['head']), 'training_hidden': array_sha(model['training_hidden'])}


def save_reduced(path, model, scaler, case, map_hashes):
    arrays = {'head': model['head'], 'scaler_mean': scaler.mean_, 'scaler_scale': scaler.scale_}
    arrays['map_recipe_json'] = np.asarray(json.dumps({'schema': 'seeded-digits-map.v1', 'case': case,
        'generator': 'numpy.default_rng.PCG64', 'numpy_version': np.__version__,
        'map_hashes': map_hashes, 'decoder': 'study.py:maps_for'}))
    for i, layer in enumerate(model['layers']):
        arrays[f'left{i}'] = layer['left']
        arrays[f'u{i}'] = layer['u']
    np.savez_compressed(path, **arrays)
    return sha(path)


def repeat_inference(call):
    for _ in range(5):
        result = call()
    return result


def digits_cases(output):
    assert sha(OLD / 'split.json') == PROTOCOL['original_split_sha256']
    assert sha(OLD / 'selection_lock.json') == PROTOCOL['original_selection_lock_sha256']
    split = json.loads((OLD / 'split.json').read_text())
    x, labels = load_digits(return_X_y=True)
    assert array_sha(x) == split['x_sha256'] and array_sha(labels) == split['y_sha256']
    train, test = np.asarray(split['train']), np.asarray(split['test'])
    scaler, standardization = timed(lambda: StandardScaler().fit(x[train]))
    train_x = scaler.transform(x[train])
    test_x = scaler.transform(x[test])
    y = np.eye(10)[labels[train]]
    predictions, results = {'labels': labels[test]}, []
    original_scores = np.load(OLD / 'test_predictions.npz', allow_pickle=False)
    for case in PROTOCOL['digits_cases']:
        name = f'seed{case["seed"]}_d{case["d"]}_r{case["r"]}'
        (initial, maps), generation_cost = timed(lambda: maps_for(case))
        args = (train_x, y, initial, maps, case['lambda'], case['gamma'])
        result, models = paired(output, 'digits_full_analytic_fit', name,
                                {'dense': lambda: fit_model(*args, 'dense'),
                                 'reduced': lambda: fit_model(*args, 'reduced')}, compare_models)
        result['case'] = case
        result['map_generation_cost'] = generation_cost
        result['map_hashes'] = [array_sha(v) for v in [initial, *maps]]
        if len(models) != 2:
            results.append(result)
            continue
        result['model_hashes'] = {arm: model_hashes(model) for arm, model in models.items()}
        result['checkpoint_sha256'] = save_reduced(output / (name + '_reduced.npz'), models['reduced'], scaler,
                                                   case, result['map_hashes'])
        scores = {arm: forward(test_x, initial, maps, model) for arm, model in models.items()}
        result['test_scores'] = difference(scores['dense'], scores['reduced'])
        result['prediction_disagreements'] = int(np.sum(scores['dense'].argmax(1) != scores['reduced'].argmax(1)))
        result['correct_of_360'] = {arm: int(np.sum(score.argmax(1) == labels[test])) for arm, score in scores.items()}
        for arm, score in scores.items():
            predictions[name + '_' + arm] = score
        if case['d'] == 32:
            result['original_sealed_scores'] = {
                arm: difference(score, original_scores[f'seed{case["seed"]}_deepafl']) for arm, score in scores.items()}
        compiled, compile_cost = {}, {}
        for arm, model in models.items():
            compiled[arm], compile_cost[arm] = timed(lambda model=model: compile_folded_two_layer(maps, model))
        result['folded_compile_cost'] = compile_cost
        def compare_folded(a, b):
            check = difference(a, b)
            predictions_equal = int(np.sum(a.argmax(1) != b.argmax(1))) == 0
            return {'scores': check, 'pass': check['within_frozen_tolerance'] and predictions_equal}
        folded_summary, folded_scores = paired(output, 'five_folded_inference_calls', name,
            {arm: (lambda arm=arm: repeat_inference(lambda: forward_folded(test_x, initial, maps, compiled[arm])))
             for arm in ['dense', 'reduced']}, compare_folded)
        result['folded_inference'] = folded_summary
        result['folded_vs_unfolded'] = {arm: difference(folded_scores[arm], scores[arm]) for arm in scores}
        checks = [result['test_scores']['within_frozen_tolerance'], result['prediction_disagreements'] == 0,
                  all(v['within_frozen_tolerance'] for v in result.get('original_sealed_scores', {}).values()),
                  all(v['within_frozen_tolerance'] for v in result['folded_vs_unfolded'].values()),
                  not result['failures'], not folded_summary['failures']]
        result['all_equivalence_checks_pass'] = all(checks)
        result['residual_parameters'] = {arm: sum(stored_parameters(v) for v in model['layers'])
                                         for arm, model in models.items()}
        d, r, c = case['d'], case['r'], 10
        result['logical_bytes_per_client_two_layers'] = {
            'old_upload': 8*(3*(d*d+d*c)+2*(r*r+r*d)),
            'new_upload': 8*(3*(d*d+d*c)+2*(r*r+r*c)),
            'old_broadcast': 8*(3*d*c+2*r*d),
            'new_broadcast_with_both_factors': 8*(3*d*c+2*c*(r+d)),
            'excludes_shared_maps_transport_security_and_retries': True}
        results.append(result)
        dump(output / 'digits_progress.json', results)
        print(json.dumps({'phase': 'digits_done', 'name': name,
                          'fit_ratio': result.get('wall_seconds', {}).get('ratio_of_medians'),
                          'failed_pairs': len(result['failures']),
                          'disagreements': result['prediction_disagreements'],
                          'correct': result['correct_of_360']}), flush=True)
    np.savez_compressed(output / 'predictions.npz', **predictions)
    return results, standardization


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter(), time.process_time()
    lock = {'protocol_sha256': sha(HERE / 'PROTOCOL.json'),
            'source_sha256': {name: sha(HERE / name) for name in ['kernels.py', 'study.py', 'controls.py']},
            'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=HERE, text=True).strip(),
            'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
            'sklearn': sklearn.__version__, 'threadpools': threadpool_info(),
            'test_data_already_used_in_prior_locked_study': True,
            'purpose_of_test_reuse': 'deterministic implementation equivalence; no new hyperparameter selection'}
    dump(output / 'run_lock.json', lock)
    controls = run_controls(output)
    kernels = kernel_cases(output)
    digits, standardization = digits_cases(output)
    report = {'run_lock_sha256': sha(output / 'run_lock.json'), 'kernel_cases': kernels,
              'controls_sha256': sha(output / 'controls.json'),
              'ordinary_controls_pass': controls['ordinary_all_pass'],
              'invalid_controls_rejected': controls['invalid_all_rejected'],
              'digits_cases': digits, 'train_scaler_fit_cost': standardization,
              'total_cost': {'wall_seconds': time.perf_counter()-started[0],
                             'cpu_seconds': time.process_time()-started[1]},
              'predictions_sha256': sha(output / 'predictions.npz'),
              'observations_sha256': sha(output / 'observations.jsonl'),
              'limitations': ['bounded one-process CPU evidence; not a BP speed comparison',
                              'full analytic learning quality remains the prior method, not necessarily BP quality',
                              'n*d hidden state and full ridge fits remain',
                              'saved U is incoming-layer specific; never reconstruct from final head',
                              'no numerical rank truncation or claimed universal floating-point equivalence',
                              'folded inference is fair across both arms; no universal inference gain claimed',
                              'no WAN, independent users, real agent trajectory or native HIA execution']}
    dump(output / 'report.json', report)
    print(json.dumps({'phase': 'complete', 'total_cost': report['total_cost'],
                      'kernel_failed_pairs': sum(len(c['failures']) for c in kernels),
                      'dense_output_failed_pairs': sum(len(c['dense_output_profile']['failures']) for c in kernels),
                      'digits_failed_pairs': sum(len(c['failures']) for c in digits),
                      'digits_failed_equivalence_cases': sum(not c.get('all_equivalence_checks_pass', False) for c in digits)}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output_already_existed = args.output.exists()
    with threadpool_limits(limits=1):
        try:
            run(args.output)
        except Exception as exc:
            fatal = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
            if not output_already_existed and args.output.is_dir():
                dump(args.output / 'fatal.json', fatal)
            raise
