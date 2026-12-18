"""Sealed raw-cap VarPro versus matched joint projected Adam pilot.

No phase runs on import.  `seal` creates only a prospective protocol; `qualify`
uses disjoint numerical-check inputs; `fit` creates training/validation only;
`evaluate` refuses to run before complete candidate sealing.  The existing
audited complete-law model is loaded read-only and never edited.
"""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

SEEDS = (972211, 972217, 972223)
POPS = (975509, 975521)
ARMS = ('moving_boundary', 'current_control')
METHODS = ('varpro', 'joint')
CONDS = ('id', 'amplitude', 'timing', 'noise', 'half_step', 'quarter_step')
DT = (.025, .025, .025, .025, .0125, .00625)
BUDGET, RIDGE, RATE, EPOCHS = 1000., 1e-10, .003, 80
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def require(value, message):
    if not value:
        raise AssertionError(message)


def environment():
    return {'python': platform.python_version(), 'numpy': np.__version__,
            'threads': {key: os.environ.get(key) for key in THREADS},
            'arithmetic': 'NumPy FP64 CPU; no GPU speed or energy claim'}


def protocol(model_dir):
    return {'name': 'raw-cap complete-law variable projection pilot', 'version': 1,
            'source_sha256': {name: sha(model_dir / name) for name in ('model.py', 'geometry.npz')},
            'training_program_sha256': sha(Path(__file__)), 'arms': ARMS, 'methods': METHODS,
            'initialization_seeds': SEEDS, 'train_seeds': [s + 1000 for s in SEEDS],
            'validation_seeds': [s + 2000 for s in SEEDS], 'test_population_seeds': POPS,
            'qualification_seed': 972099, 'train_latent_examples': 128,
            'validation_latent_examples': 64, 'test_latent_examples_per_population': 256,
            'views': CONDS, 'time_steps': DT, 'views_are_independent_labels': False,
            'B': BUDGET, 'raw_ridge': RIDGE, 'epochs': EPOCHS,
            'objective': '0.5 mean squared error over six equally weighted views + 0.5 raw_ridge ||raw_head||^2',
            'normalization': 'Fixed initial six-view training mean only; unit scale; no learned feature scaling',
            'head_initialization': 'Same exact constrained training solve for both methods',
            'joint_head_coordinates': 'v=raw_head/B; projected unit ball after each Adam step',
            'hidden_optimizer': {'method': 'Adam', 'rate': RATE, 'beta1': .9, 'beta2': .999,
                                 'epsilon': 1e-8, 'group_norm_clip': 1.},
            'joint_head_optimizer': 'Same Adam settings, independent v/offset group clipping',
            'checkpoints': list(range(0, EPOCHS + 1, 10)),
            'selection': 'Earliest minimum of worst six-view validation NMSE; no test selection',
            'quality_target': 'Worst validation NMSE <= 0.40; report first checkpoint time or not reached',
            'readout_dimension': 12, 'hidden_parameters': 148,
            'total_parameters_joint': 161, 'explicit_query_feature_expansion': False,
            'qualification': 'Readout KKT and active/inactive caps; full-law envelope directional differences with re-solved inner heads; feasible joint projection',
            'costs': 'Feature passes, SVD/secular solves, complete forward+adjoint, optimizer, checkpoint/diagnostic work and whole wall time retained',
            'failure_policy': 'All twelve attempts retained; failed qualification blocks fitting; no silent retry',
            'fit_or_holdout_generated_by_sealing': False}


def load_model(model_dir):
    spec = importlib.util.spec_from_file_location('hepta_varpro_audited_model', model_dir / 'model.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_seal(output, model_dir):
    wanted = json.loads((output / 'PROTOCOL.json').read_text())
    require(wanted == json.loads(json.dumps(protocol(model_dir))), 'source/protocol changed')
    require(all(os.environ.get(key) == '1' for key in THREADS), 'one numerical thread required')
    return wanted


def data_views(seed, count):
    rng = np.random.default_rng(seed)
    a, b = rng.uniform(-1., 1., (2, count))
    query, starts = rng.choice([-1., 1.], count), rng.integers(14, 21, count)
    x = np.zeros((count, 40, 5))
    x[:, :4, 0], x[:, :4, 1] = a[:, None], 1.
    for i, start in enumerate(starts):
        x[i, start:start + 4, 2], x[i, start:start + 4, 3] = b[i], 1.
    x[:, 30:, 4] = query[:, None]
    y = np.where(query < 0, a, b)
    nuisance = np.random.default_rng(seed + 1000000)
    first, second, ask = (nuisance.integers(0, 5, count), nuisance.integers(12, 25, count),
                          nuisance.integers(29, 36, count))
    timing = np.zeros_like(x)
    for i in range(count):
        timing[i, first[i]:first[i] + 4, 0], timing[i, first[i]:first[i] + 4, 1] = a[i], 1.
        timing[i, second[i]:second[i] + 4, 2], timing[i, second[i]:second[i] + 4, 3] = b[i], 1.
        timing[i, ask[i]:, 4] = query[i]
    amplitude, noise = x.copy(), x.copy()
    amplitude[:, :, (0, 2)] *= 1.5
    noise[:, :, (0, 2)] += nuisance.normal(0, .03, (count, 40, 2))
    return [(x, y, .025), (amplitude, 1.5 * y, .025), (timing, y.copy(), .025),
            (noise, y.copy(), .025), (np.repeat(x, 2, axis=1), y.copy(), .0125),
            (np.repeat(x, 4, axis=1), y.copy(), .00625)]


def exact_norm_squared(vector):
    return sum(Fraction.from_float(float(value))**2 for value in vector)


def feasible(vector, budget=BUDGET):
    vector = vector.copy()
    if exact_norm_squared(vector) > Fraction.from_float(float(budget))**2:
        vector *= budget / np.linalg.norm(vector) * (1 - 8 * np.finfo(float).eps)
    require(exact_norm_squared(vector) <= Fraction.from_float(float(budget))**2, 'stored cap violation')
    return vector


def solve_head(feature, target, fixed_center, budget=BUDGET):
    mean_x, mean_y = feature.mean(0), float(target.mean())
    x, y = (feature - mean_x) / np.sqrt(len(target)), (target - mean_y) / np.sqrt(len(target))
    u, singular, vt = np.linalg.svd(x, full_matrices=False)
    c = u.T @ y

    def at(multiplier):
        return vt.T @ (singular * c / (singular * singular + RIDGE + multiplier))

    coefficient, multiplier, iterations = at(0.), 0., 0
    if np.linalg.norm(coefficient) > budget:
        lower, upper = 0., max(float(singular[0]**2), RIDGE)
        while np.linalg.norm(at(upper)) > budget:
            upper *= 2
        for iterations in range(1, 101):
            middle = (lower + upper) / 2
            if np.linalg.norm(at(middle)) > budget:
                lower = middle
            else:
                upper = middle
        multiplier, coefficient = upper, at(upper)
    coefficient = feasible(coefficient, budget)
    offset = mean_y - (mean_x - fixed_center) @ coefficient
    residual = (feature - fixed_center) @ coefficient + offset - target
    stationarity = x.T @ (x @ coefficient - y) + (RIDGE + multiplier) * coefficient
    kkt = float(np.linalg.norm(stationarity))
    require(kkt <= 5e-13 * max(1., float(np.linalg.norm(x.T @ y))), 'readout KKT residual')
    require(abs(float(residual.mean())) <= 1e-11, 'readout intercept residual')
    record = {'raw_norm': float(np.linalg.norm(coefficient)), 'cap_multiplier': multiplier,
              'raw_ridge': RIDGE, 'KKT_residual': kkt, 'mean_residual': float(residual.mean()),
              'complementarity_residual': float(multiplier * abs(coefficient @ coefficient - budget**2)),
              'singular_values': singular.tolist(), 'secular_iterations': iterations,
              'objective': .5 * float(np.mean(residual**2)) + .5 * RIDGE * float(coefficient @ coefficient)}
    return coefficient, np.asarray([offset]), record


def collect(models, params, views, times, category):
    begin = time.perf_counter()
    runs = [models[dt].forward(params, x) for x, _, dt in views]
    times[category] = times.get(category, 0.) + time.perf_counter() - begin
    return np.stack([run['features'] for run in runs]), runs


def inner(feature, targets, params, times, category='head_solve'):
    begin = time.perf_counter()
    result = solve_head(feature.reshape(-1, 12), targets.reshape(-1), params['center'])
    times[category] = times.get(category, 0.) + time.perf_counter() - begin
    return result


def backward(models, params, views, trainable, times):
    begin = time.perf_counter()
    gradient = {key: np.zeros_like(params[key]) for key in trainable}
    runs = []
    for x, y, dt in views:
        run = models[dt].forward(params, x, y, gradient=True)
        runs.append(run)
        for key in gradient:
            gradient[key] += run['gradient'][key] / len(views)
    times['forward_and_adjoint'] = times.get('forward_and_adjoint', 0.) + time.perf_counter() - begin
    return gradient, runs


def predictions(feature, params):
    return (feature - params['center']) @ params['readout'] + params['offset'][0]


def objective(prediction, target, params):
    return .5 * float(np.mean((prediction - target)**2)) + .5 * RIDGE * float(params['readout'] @ params['readout'])


def observability(model, params, inputs):
    """Training-only query counterfactuals; no extra input to the predictor."""
    result, x = {}, inputs[:16]
    for label, channel, marker in (('a', 0, 1), ('b', 2, 3)):
        derivatives = []
        for query in (-1., 1.):
            plus, minus = x.copy(), x.copy()
            plus[:, :, 4] = query * (x[:, :, 4] != 0)
            minus[:, :, 4] = plus[:, :, 4]
            plus[:, :, channel] += 1e-4 * x[:, :, marker]
            minus[:, :, channel] -= 1e-4 * x[:, :, marker]
            derivatives.append((model.forward(params, plus)['features'] -
                                model.forward(params, minus)['features']) / 2e-4)
        norms = np.linalg.norm(derivatives[1] - derivatives[0], axis=1)
        result[label] = {'query_gate_feature_derivative_norms': norms.tolist(),
                         'B1000_insufficient_for_unit_gate_count': int(np.sum(BUDGET * norms < 1.)),
                         'examples': len(x)}
    return result


def adam_group(values, gradients, moments, epoch):
    norm = float(np.sqrt(sum(np.sum(g*g) for g in gradients.values())))
    require(np.isfinite(norm), 'nonfinite gradient')
    for key in values:
        g = gradients[key] / max(1., norm)
        first, second = moments[key]
        first[:] = .9 * first + .1 * g
        second[:] = .999 * second + .001 * g*g
        values[key] -= RATE * (first / (1 - .9**epoch)) / (np.sqrt(second / (1 - .999**epoch)) + 1e-8)
    return norm


def qualify(output, model_dir, module):
    require(not (output / 'QUALIFICATION.json').exists(), 'qualification already attempted')
    rows = []
    views = data_views(972099, 8)
    targets = np.stack([y for _, y, _ in views])
    rng = np.random.default_rng(972097)
    for arm in ARMS:
        models = {dt: module.Network(arm, dt, model_dir / 'geometry.npz') for dt in set(DT)}
        p = module.initialize(972093)
        p['center'], p['scale'] = np.zeros(12), np.ones(12)
        f, _ = collect(models, p, views, {}, 'qualification')
        p['center'] = f.reshape(-1, 12).mean(0)
        for budget in (1., 1e9):
            _, _, record = solve_head(f.reshape(-1, 12), targets.reshape(-1), p['center'], budget)
            require((record['cap_multiplier'] > 0) == (budget == 1.), 'active/inactive qualification not exercised')
            rows.append({'arm': arm, 'check': 'cap_regime', 'budget': budget, **record})
        p['readout'], p['offset'], _ = inner(f, targets, p, {})
        gradient, _ = backward(models, p, views, module.TRAINABLE, {})
        for index in range(3):
            direction = {key: rng.normal(size=p[key].shape) for key in module.TRAINABLE[:-2]}
            norm = np.sqrt(sum(np.sum(v*v) for v in direction.values()))
            direction = {key: value/norm for key, value in direction.items()}
            analytic = sum(float(np.sum(gradient[k] * v)) for k, v in direction.items())
            values = []
            for sign in (-1., 1.):
                candidate = module.copy_parameters(p)
                for key, vector in direction.items():
                    candidate[key] += sign * 1e-4 * vector
                ff, _ = collect(models, candidate, views, {}, 'qualification')
                candidate['readout'], candidate['offset'], record = inner(ff, targets, candidate, {})
                values.append(record['objective'])
            finite = (values[1] - values[0]) / 2e-4
            passed = abs(finite - analytic) <= 2e-6 + 1e-4 * abs(finite)
            rows.append({'arm': arm, 'check': 'envelope_direction', 'direction': index,
                         'analytic': analytic, 'finite_difference': finite, 'passed': passed})
    require(all(row.get('passed', True) for row in rows), 'envelope qualification failed')
    require(exact_norm_squared(feasible(np.arange(1., 13.) * 1000)) <= int(BUDGET)**2,
            'joint projection qualification failed')
    result = {'passed': True, 'rows': rows, 'environment': environment(),
              'formal_training_or_validation_or_test_generated': False,
              'qualification_seed': 972099, 'protocol_sha256': sha(output / 'PROTOCOL.json')}
    write(output / 'QUALIFICATION.json', result)
    return result


def train_one(module, model_dir, arm, method, seed, train, valid, output):
    begin, times = time.perf_counter(), {}
    models = {dt: module.Network(arm, dt, model_dir / 'geometry.npz') for dt in set(DT)}
    params = module.initialize(seed)
    params['center'], params['scale'] = np.zeros(12), np.ones(12)
    targets, validation_targets = (np.stack([y for _, y, _ in view]) for view in (train, valid))
    feature, _ = collect(models, params, train, times, 'feature_forward')
    params['center'] = feature.reshape(-1, 12).mean(0)
    params['readout'], params['offset'], initial_head = inner(feature, targets, params, times)
    initial = module.copy_parameters(params)
    diagnostic_began = time.perf_counter()
    initial_observability = observability(models[.025], params, train[0][0])
    times['observability_diagnostics'] = time.perf_counter() - diagnostic_began
    hidden = module.TRAINABLE[:-2]
    moments = {key: (np.zeros_like(params[key]), np.zeros_like(params[key])) for key in hidden}
    head_values = {'v': params['readout'] / BUDGET, 'offset': params['offset'].copy()}
    head_moments = {key: (np.zeros_like(value), np.zeros_like(value)) for key, value in head_values.items()}
    arrays, trace, step_trace, best, best_score = {}, [], [], None, float('inf')
    training_before = []

    def checkpoint(epoch):
        nonlocal best, best_score
        ff, _ = collect(models, params, train, times, 'feature_forward')
        coefficient, offset, optimum = inner(ff, targets, params, times,
            'head_solve' if method == 'varpro' else 'diagnostic_head_solve')
        if method == 'varpro':
            params['readout'], params['offset'] = coefficient, offset
        vv, _ = collect(models, params, valid, times, 'validation_forward')
        tp, vp = predictions(ff, params), predictions(vv, params)
        nmse = np.mean((vp - validation_targets)**2, axis=1) / np.mean(validation_targets**2, axis=1)
        score = float(nmse.max())
        current_objective = objective(tp, targets, params)
        require(current_objective >= optimum['objective'] - 1e-10, 'negative head optimality gap')
        if score < best_score:
            best_score, best = score, (epoch, module.copy_parameters(params))
        for name, value in (('train_features', ff), ('validation_features', vv),
                            ('train_prediction', tp), ('validation_prediction', vp)):
            arrays[f'epoch_{epoch}__{name}'] = value
        for key, value in params.items():
            arrays[f'epoch_{epoch}__parameter_{key}'] = value.copy()
        trace.append({'epoch': epoch, 'worst_validation_nmse': score,
            'validation_nmse_by_view': nmse.tolist(),
            'training_nmse_by_view': (np.mean((tp-targets)**2,axis=1)/np.mean(targets**2,axis=1)).tolist(),
            'objective': current_objective, 'optimal_training_head_objective': optimum['objective'],
            'head_optimality_gap': max(0., current_objective-optimum['objective']),
            'raw_head_norm': float(np.linalg.norm(params['readout'])),
            'train_raw_feature_singular_values': optimum['singular_values'],
            'elapsed_seconds': time.perf_counter() - begin, 'optimal_head_diagnostics': optimum})

    checkpoint(0)
    for epoch in range(1, EPOCHS + 1):
        head_record = None
        if method == 'varpro':
            feature, _ = collect(models, params, train, times, 'feature_forward')
            params['readout'], params['offset'], head_record = inner(feature, targets, params, times)
        gradient, runs = backward(models, params, train, module.TRAINABLE, times)
        before = np.stack([run['prediction'] for run in runs])
        training_before.append(before)
        before_objective = objective(before, targets, params)
        update = time.perf_counter()
        hidden_norm = adam_group({key: params[key] for key in hidden},
                                 {key: gradient[key] for key in hidden}, moments, epoch)
        head_norm = None
        if method == 'joint':
            head_gradient = {'v': BUDGET * (gradient['readout'] + RIDGE * params['readout']),
                             'offset': gradient['offset']}
            head_norm = adam_group(head_values, head_gradient, head_moments, epoch)
            params['readout'] = feasible(BUDGET * head_values['v'])
            head_values['v'] = params['readout'] / BUDGET
            params['offset'] = head_values['offset'].copy()
        times['optimizer'] = times.get('optimizer', 0.) + time.perf_counter() - update
        step_trace.append({'epoch': epoch, 'objective_before_update': before_objective,
            'hidden_group_gradient_norm': hidden_norm, 'head_coordinate_group_gradient_norm': head_norm,
            'readout_inner_solve': head_record,
            'mass_error': max(run['mass_error'] for run in runs),
            'minimum_state': min(run['minimum_state'] for run in runs),
            'hidden_block_gradient_norms': {key: float(np.linalg.norm(gradient[key])) for key in hidden}})
        if epoch % 10 == 0:
            checkpoint(epoch)
            write(output / f'progress_{seed}_{arm}_{method}.json', {'trace': trace, 'steps': step_trace,
                   'heldout_accessed': False, 'times': times})
            print(json.dumps({'seed': seed, 'arm': arm, 'method': method, 'epoch': epoch,
                              'worst_validation_nmse': trace[-1]['worst_validation_nmse']}), flush=True)
    arrays['training_prediction_before_update'] = np.stack(training_before)
    for phase, p in (('initial', initial), ('final', params), ('selected', best[1])):
        for key, value in p.items():
            arrays[f'{phase}__{key}'] = value.copy()
    diagnostic_began = time.perf_counter()
    final_observability = observability(models[.025], params, train[0][0])
    times['observability_diagnostics'] += time.perf_counter() - diagnostic_began
    file = output / f'candidate_{seed}_{arm}_{method}.npz'
    np.savez_compressed(file, **arrays)
    threshold_times = [row['elapsed_seconds'] for row in trace if row['worst_validation_nmse'] <= .40]
    record = {'status': 'complete', 'seed': seed, 'arm': arm, 'method': method,
              'selected_epoch': best[0], 'selected_validation_score': best_score,
              'quality_target_first_checkpoint_seconds': min(threshold_times) if threshold_times else None,
              'quality_target_reached': bool(threshold_times), 'trace': trace, 'steps': step_trace,
              'initial_head': initial_head, 'times': times, 'whole_seconds': time.perf_counter() - begin,
              'artifact': file.name, 'artifact_sha256': sha(file),
              'head_solver_was_differentiated': False, 'hidden_BP_used': True,
              'initial_observability': initial_observability, 'final_observability': final_observability,
              'parameter_deltas': {phase: {key: float(np.linalg.norm(p[key]-initial[key]))
                                  for key in module.TRAINABLE}
                                  for phase, p in (('final', params), ('selected', best[1]))},
              'selected_hidden_training_used': any(np.linalg.norm(best[1][key]-initial[key]) > 1e-12
                                                   for key in hidden)}
    write(output / f'fit_{seed}_{arm}_{method}.json', record)
    return record


def fit(output, model_dir, module):
    qualification = json.loads((output / 'QUALIFICATION.json').read_text())
    require(qualification['passed'] and qualification['environment'] == environment(), 'qualification/runtime mismatch')
    require(qualification['protocol_sha256'] == sha(output / 'PROTOCOL.json'), 'qualification protocol mismatch')
    require(not (output / 'FIT_STARTED.json').exists(), 'fit already attempted')
    write(output / 'FIT_STARTED.json', {'protocol_sha256': sha(output / 'PROTOCOL.json'), 'environment': environment()})
    began, records, inputs = time.perf_counter(), [], {}
    for index, seed in enumerate(SEEDS):
        train, valid = data_views(seed + 1000, 128), data_views(seed + 2000, 64)
        raw = {f'{split}__{condition}__{name}': pair[j] for split, views in (('train', train), ('validation', valid))
               for condition, pair in zip(CONDS, views, strict=True) for j, name in enumerate(('x', 'y'))}
        data_path = output / f'data_{seed}.npz'
        np.savez_compressed(data_path, **raw)
        inputs[data_path.name] = sha(data_path)
        for arm in ARMS[index % 2:] + ARMS[:index % 2]:
            for method in METHODS[index % 2:] + METHODS[:index % 2]:
                attempted = time.perf_counter()
                try:
                    records.append(train_one(module, model_dir, arm, method, seed, train, valid, output))
                except Exception:
                    record = {'status': 'failed', 'seed': seed, 'arm': arm, 'method': method,
                              'traceback': traceback.format_exc(), 'silent_retry': False,
                              'seconds': time.perf_counter()-attempted}
                    records.append(record)
                    write(output / f'fit_{seed}_{arm}_{method}.json', record)
    result = {'records': records, 'input_sha256': inputs,
              'all_twelve_completed': len(records) == 12 and all(r['status'] == 'complete' for r in records),
              'holdout_generated': False, 'wall_seconds': time.perf_counter()-began}
    write(output / 'FIT.json', result)
    write(output / 'CANDIDATES_SEAL.json', {'fit_sha256': sha(output / 'FIT.json'), 'input_sha256': inputs,
          'protocol_sha256': sha(output / 'PROTOCOL.json'), 'qualification_sha256': sha(output / 'QUALIFICATION.json'),
          'candidate_sha256': {r['artifact']: r['artifact_sha256'] for r in records if r['status'] == 'complete'},
          'all_twelve_completed': result['all_twelve_completed']})
    return result


def evaluate(output, model_dir, module):
    require(json.loads((output / 'QUALIFICATION.json').read_text())['environment'] == environment(),
            'evaluation runtime differs from qualified fitting runtime')
    seal = json.loads((output / 'CANDIDATES_SEAL.json').read_text())
    require(seal['all_twelve_completed'], 'incomplete pilot; evaluation remains blocked')
    require(sha(output / 'FIT.json') == seal['fit_sha256'], 'changed fit')
    require(sha(output / 'PROTOCOL.json') == seal['protocol_sha256'], 'changed protocol')
    require(sha(output / 'QUALIFICATION.json') == seal['qualification_sha256'], 'changed qualification')
    for name, digest in {**seal['input_sha256'], **seal['candidate_sha256']}.items():
        require(sha(output / name) == digest, 'changed sealed artifact: ' + name)
    with (output / 'EVALUATION_STARTED.json').open('x') as stream:
        json.dump({'candidate_seal_sha256': sha(output / 'CANDIDATES_SEAL.json'), 'populations': POPS}, stream)
    records = json.loads((output / 'FIT.json').read_text())['records']
    rows, artifacts = [], {}
    for pop in POPS:
        views = data_views(pop, 256)
        raw = {f'{condition}__{name}': pair[j] for condition, pair in zip(CONDS, views, strict=True)
               for j, name in enumerate(('x', 'y'))}
        path = output / f'population_{pop}.npz'
        np.savez_compressed(path, **raw)
        artifacts[path.name] = sha(path)
        for record in records:
            archive = np.load(output / record['artifact'], allow_pickle=False)
            p = {key: archive['selected__' + key] for key in module.TRAINABLE + ('center', 'scale')}
            require(exact_norm_squared(p['readout']) <= int(BUDGET)**2, 'selected raw cap violation')
            saved = {}
            for condition, (x, y, dt) in zip(CONDS, views, strict=True):
                start = time.perf_counter()
                run = module.Network(record['arm'], dt, model_dir / 'geometry.npz').forward(p, x)
                duration = time.perf_counter() - start
                mse = float(np.mean((run['prediction']-y)**2))
                rows.append({'population': pop, 'seed': record['seed'], 'arm': record['arm'],
                    'method': record['method'], 'condition': condition, 'mse': mse,
                    'zero_mse': float(np.mean(y*y)), 'nmse': mse / float(np.mean(y*y)),
                    'seconds': duration, 'mass_error': run['mass_error'], 'minimum_state': run['minimum_state']})
                for name in ('prediction', 'features', 'final_state', 'final_boundary_state'):
                    saved[condition + '__' + name] = run[name]
            path = output / f'predictions_{pop}_{record["seed"]}_{record["arm"]}_{record["method"]}.npz'
            np.savez_compressed(path, **saved)
            artifacts[path.name] = sha(path)
    result = {'rows': rows, 'artifacts': artifacts, 'expected_rows': 144,
              'test_fitting_or_selection': False, 'correlated_views': True}
    require(len(rows) == 144, 'evaluation matrix incomplete')
    write(output / 'EVALUATION.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('seal', 'qualify', 'fit', 'evaluate'), required=True)
    parser.add_argument('--model-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.phase == 'seal':
        args.output.mkdir(parents=True, exist_ok=False)
        write(args.output / 'PROTOCOL.json', protocol(args.model_dir))
        print(json.dumps({'sealed': True, 'protocol_sha256': sha(args.output / 'PROTOCOL.json'),
                          'training_validation_or_holdout_generated': False}))
        return
    check_seal(args.output, args.model_dir)
    module = load_model(args.model_dir)
    if args.phase == 'qualify':
        require(not (args.output / 'QUALIFICATION.json').exists(), 'qualification already attempted')
        with (args.output / 'QUALIFICATION_STARTED.json').open('x') as stream:
            json.dump({'protocol_sha256': sha(args.output / 'PROTOCOL.json'),
                       'environment': environment()}, stream)
        try:
            result = qualify(args.output, args.model_dir, module)
        except Exception:
            write(args.output / 'QUALIFICATION.json', {'passed': False, 'exception': traceback.format_exc(),
                                                     'environment': environment()})
            raise
    else:
        result = (fit if args.phase == 'fit' else evaluate)(args.output, args.model_dir, module)
    print(json.dumps({'phase': args.phase, 'complete': True,
                      'passed': result.get('passed'), 'all_twelve_completed': result.get('all_twelve_completed')}))


if __name__ == '__main__':
    main()
