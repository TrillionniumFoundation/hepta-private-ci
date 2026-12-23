"""Sealed qualification, fitting, then held-out population evaluation."""
import argparse
import json
from pathlib import Path
import time
import traceback

import numpy as np

from common import (CONDS, EPOCHS, HEAD_PENALTY, LEARNING_RATE, POPULATIONS, RIDGES,
                    SEEDS, check_seal, diagnostics, digest, environment, population,
                    ridge, seal, sources, task, write_json)
from model import ARMS, TRAINABLE, Network, copy_parameters, initialize
from qualify import qualify


def mse(run, y):
    return float(np.mean((run['prediction']-y)**2))


def train_one(arm, seed, output, data):
    began = time.perf_counter()
    model, p = Network(arm), initialize(seed)
    x, y, xv, yv = (data[k] for k in ('train_x', 'train_y', 'validation_x', 'validation_y'))
    feature_started = time.perf_counter()
    first = model.forward(p, x)
    valid_first = model.forward(p, xv)
    p['center'] = first['features'].mean(0)
    p['scale'] = np.maximum(first['features'].std(0), .001)
    train_features = (first['features']-p['center'])/p['scale']
    validation_features = (valid_first['features']-p['center'])/p['scale']
    feature_seconds = time.perf_counter()-feature_started
    ridge_started = time.perf_counter()
    grid_weights, grid_train, grid_validation, grid_residual = [], [], [], []
    for value in RIDGES:
        weights, residual = ridge(train_features, y, value)
        grid_weights.append(weights)
        grid_train.append(train_features@weights[:-1]+weights[-1])
        grid_validation.append(validation_features@weights[:-1]+weights[-1])
        grid_residual.append(residual)
    grid_loss = np.mean((np.array(grid_validation)-yv)**2, axis=1)
    frozen_index = int(np.argmin(grid_loss))
    frozen = copy_parameters(p)
    frozen['readout'], frozen['offset'] = grid_weights[frozen_index][:-1], grid_weights[frozen_index][-1:]
    initial_weights, initial_residual = ridge(train_features, y, HEAD_PENALTY)
    p['readout'], p['offset'] = initial_weights[:-1], initial_weights[-1:]
    ridge_seconds = time.perf_counter()-ridge_started
    initial = copy_parameters(p)
    best, best_loss, best_epoch = copy_parameters(p), float('inf'), -1
    first_moment = {k: np.zeros_like(p[k]) for k in TRAINABLE}
    second_moment = {k: np.zeros_like(p[k]) for k in TRAINABLE}
    traces, checkpoint_train, checkpoint_valid = [], [], []
    checkpoints = {k: [] for k in p}
    training_predictions, gradient_norms, training_objectives = [], [], []
    all_mass, min_state = first['mass_error'], first['minimum_state']
    train_seconds, validation_seconds = 0., 0.

    def checkpoint(epoch):
        nonlocal best, best_loss, best_epoch, validation_seconds, all_mass, min_state
        start = time.perf_counter()
        tr, va = model.forward(p, x, y), model.forward(p, xv, yv)
        loss = mse(va, yv)
        if loss < best_loss:
            best, best_loss, best_epoch = copy_parameters(p), loss, epoch
        checkpoint_train.append(tr['prediction'])
        checkpoint_valid.append(va['prediction'])
        for key in p:
            checkpoints[key].append(p[key].copy())
        traces.append({'epoch': epoch, 'train_mse': mse(tr, y), 'validation_mse': loss,
                       'head_norm': float(np.linalg.norm(p['readout'])),
                       'hidden_delta_l2': float(np.sqrt(sum(np.sum((p[k]-initial[k])**2)
                                                           for k in TRAINABLE[:-2]))),
                       **diagnostics(tr)})
        all_mass = max(all_mass, tr['mass_error'], va['mass_error'])
        min_state = min(min_state, tr['minimum_state'], va['minimum_state'])
        validation_seconds += time.perf_counter()-start

    checkpoint(0)
    for epoch in range(1, EPOCHS+1):
        start = time.perf_counter()
        run = model.forward(p, x, y, gradient=True)
        gradient = run['gradient']
        gradient['readout'] += HEAD_PENALTY*p['readout']
        block_norms = [float(np.linalg.norm(gradient[k])) for k in TRAINABLE]
        norm = float(np.linalg.norm(block_norms))
        if not np.isfinite(norm):
            raise ArithmeticError('nonfinite full-state gradient')
        gradient_norms.append(block_norms)
        training_predictions.append(run['prediction'])
        training_objectives.append(run['loss']+.5*HEAD_PENALTY*float(p['readout']@p['readout']))
        for key in TRAINABLE:
            g = gradient[key]/max(1., norm)
            first_moment[key] = .9*first_moment[key]+.1*g
            second_moment[key] = .999*second_moment[key]+.001*g*g
            p[key] -= LEARNING_RATE*(first_moment[key]/(1-.9**epoch))/(np.sqrt(second_moment[key]/(1-.999**epoch))+1e-8)
        all_mass, min_state = max(all_mass, run['mass_error']), min(min_state, run['minimum_state'])
        train_seconds += time.perf_counter()-start
        if epoch % 10 == 0:
            checkpoint(epoch)
            write_json(output/f'progress_{seed}_{arm}.json', {'arm': arm, 'seed': seed, 'trace': traces,
                         'completed_training_steps': epoch, 'heldout_accessed': False})
            print(json.dumps({'phase': 'fit', 'seed': seed, 'arm': arm, 'epoch': epoch,
                              'validation_mse': traces[-1]['validation_mse']}), flush=True)
    arrays = {'initial_train_features': first['features'], 'initial_validation_features': valid_first['features'],
              'frozen_grid_weights': np.array(grid_weights), 'frozen_grid_train_prediction': np.array(grid_train),
              'frozen_grid_validation_prediction': np.array(grid_validation), 'checkpoint_epochs': np.arange(0, 81, 10),
              'checkpoint_train_prediction': np.array(checkpoint_train), 'checkpoint_validation_prediction': np.array(checkpoint_valid),
              'training_prediction_before_step': np.array(training_predictions),
              'training_regularized_objective_before_step': np.array(training_objectives),
              'parameter_block_gradient_norms': np.array(gradient_norms)}
    for name, params in (('initial', initial), ('selected', best), ('final', p), ('frozen', frozen)):
        arrays.update({name+'_'+k: v for k, v in params.items()})
    arrays.update({'checkpoint_parameter_'+k: np.array(v) for k, v in checkpoints.items()})
    artifact = output/f'candidate_{seed}_{arm}.npz'
    np.savez_compressed(artifact, **arrays)
    changes = {name: {k: float(np.linalg.norm(params[k]-initial[k])) for k in TRAINABLE}
               for name, params in (('selected', best), ('final', p))}
    result = {'status': 'complete', 'arm': arm, 'seed': seed, 'trained_steps': EPOCHS,
              'joint_trainable_scalars': 161, 'frozen_updated_scalars': 13,
              'base_stored_state_scalars': 116, 'base_state_degrees_of_freedom': 112,
              'selected_epoch': best_epoch, 'selected_validation_mse': best_loss,
              'frozen_ridge_index': frozen_index, 'frozen_ridge': RIDGES[frozen_index],
              'frozen_grid_validation_mse': grid_loss.tolist(), 'frozen_grid_normal_residual': grid_residual,
              'initial_head_normal_residual': initial_residual, 'parameter_delta_l2': changes,
              'gradient_norm_max_by_block': dict(zip(TRAINABLE, np.max(gradient_norms, axis=0).tolist())),
              'selected_hidden_training_used': any(changes['selected'][k] > 1e-12 for k in TRAINABLE[:-2]),
              'mass_error': all_mass, 'minimum_state': min_state, 'trace': traces,
              'feature_seconds': feature_seconds, 'ridge_seconds': ridge_seconds,
              'training_seconds': train_seconds, 'validation_seconds': validation_seconds,
              'whole_candidate_seconds': time.perf_counter()-began,
              'artifact': artifact.name, 'artifact_sha256': digest(artifact)}
    write_json(output/f'fit_{seed}_{arm}.json', result)
    return result


def fit(output):
    check_seal(output)
    qualification = json.loads((output/'QUALIFICATION.json').read_text())
    if not qualification['passed'] or (output/'FIT_STARTED.json').exists():
        raise ArithmeticError('qualification required; an attempted fit cannot be silently repeated')
    write_json(output/'FIT_STARTED.json', {'source_sha256': sources(), 'environment': environment()})
    began, records, data_hashes = time.perf_counter(), [], {}
    for index, seed in enumerate(SEEDS):
        x, y = task(seed+1000, 128)
        xv, yv = task(seed+2000, 64)
        data = dict(zip(('train_x', 'train_y', 'validation_x', 'validation_y'), (x, y, xv, yv)))
        path = output/f'data_{seed}.npz'
        np.savez_compressed(path, **data)
        data_hashes[path.name] = digest(path)
        for arm in ARMS[index % 2:]+ARMS[:index % 2]:
            attempted = time.perf_counter()
            try:
                records.append(train_one(arm, seed, output, data))
            except Exception as exc:
                failure = {'status': 'failed', 'arm': arm, 'seed': seed, 'exception': str(exc),
                           'traceback': traceback.format_exc(), 'silent_retry': False,
                           'attempt_seconds': time.perf_counter()-attempted}
                write_json(output/f'fit_{seed}_{arm}.json', failure)
                records.append(failure)
    result = {'records': records, 'source_sha256': sources(), 'qualification_sha256': digest(output/'QUALIFICATION.json'),
              'data_sha256': data_hashes, 'heldout_population_generated': False,
              'all_six_candidates_completed': all(r['status'] == 'complete' for r in records) and len(records) == 6,
              'wall_seconds': time.perf_counter()-began}
    write_json(output/'FIT.json', result)
    write_json(output/'CANDIDATES_SEAL.json', {'fit_sha256': digest(output/'FIT.json'), 'source_sha256': sources(),
               'candidate_sha256': {r['artifact']: r['artifact_sha256'] for r in records if r['status'] == 'complete'},
               'data_sha256': data_hashes, 'qualification_sha256': digest(output/'QUALIFICATION.json')})
    return result


def evaluate(output):
    check_seal(output)
    seal = json.loads((output/'CANDIDATES_SEAL.json').read_text())
    if seal['fit_sha256'] != digest(output/'FIT.json') or seal['source_sha256'] != sources():
        raise ArithmeticError('candidate fit/source seal mismatch')
    for name, sha in {**seal['candidate_sha256'], **seal['data_sha256']}.items():
        if digest(output/name) != sha:
            raise ArithmeticError('artifact identity mismatch: '+name)
    if (output/'EVALUATION_STARTED.json').exists():
        raise FileExistsError('held-out evaluation has already been attempted')
    write_json(output/'EVALUATION_STARTED.json', {'candidate_seal_sha256': digest(output/'CANDIDATES_SEAL.json'),
               'new_test_seeds': POPULATIONS, 'no_fitting_or_selection_in_this_phase': True})
    began, rows, files = time.perf_counter(), [], {}
    fit_result = json.loads((output/'FIT.json').read_text())
    for population_seed in POPULATIONS:
        data = population(population_seed)
        path = output/f'population_{population_seed}.npz'
        np.savez_compressed(path, **data)
        files[path.name] = digest(path)
        for record in fit_result['records']:
            if record['status'] != 'complete':
                continue
            arm, seed = record['arm'], record['seed']
            archive, outputs = np.load(output/record['artifact'], allow_pickle=False), {}
            for variant in ('selected', 'frozen'):
                p = {k: archive[variant+'_'+k] for k in initialize(seed)}
                for condition in CONDS:
                    dt = {'half_step': .0125, 'quarter_step': .00625}.get(condition, .025)
                    model = Network(arm, dt)
                    x, y = data[condition+'_x'], data[condition+'_y']
                    start = time.perf_counter()
                    run = model.forward(p, x, y)
                    wall = time.perf_counter()-start
                    key = variant+'_'+condition
                    outputs[key+'_prediction'] = run['prediction']
                    outputs[key+'_features'] = run['features']
                    outputs[key+'_first_four_final_state'] = run['final_state'][:4]
                    outputs[key+'_final_boundary_state'] = run['final_boundary_state']
                    zero_mse = float(np.mean(y*y))
                    rows.append({'population': population_seed, 'seed': seed, 'arm': arm, 'variant': variant,
                                 'condition': condition, 'dt': dt, 'mse': mse(run, y),
                                 'zero_predictor_mse': zero_mse, 'nmse': mse(run, y)/zero_mse,
                                 'inference_seconds': wall, **diagnostics(run)})
            archive.close()
            path = output/f'predictions_{population_seed}_{seed}_{arm}.npz'
            np.savez_compressed(path, **outputs)
            files[path.name] = digest(path)
            print(json.dumps({'phase': 'evaluate', 'population': population_seed,
                              'seed': seed, 'arm': arm, 'completed_rows': len(rows)}), flush=True)
    summary = []
    for arm in ARMS:
        for variant in ('selected', 'frozen'):
            for condition in CONDS:
                values = [r for r in rows if (r['arm'], r['variant'], r['condition']) == (arm, variant, condition)]
                if values:
                    summary.append({'arm': arm, 'variant': variant, 'condition': condition, 'rows': len(values),
                                    'mean_mse': float(np.mean([r['mse'] for r in values])),
                                    'mean_nmse': float(np.mean([r['nmse'] for r in values]))})
    result = {'rows': rows, 'summary': summary, 'source_sha256': sources(), 'artifact_sha256': files,
              'candidate_seal_sha256': digest(output/'CANDIDATES_SEAL.json'), 'wall_seconds': time.perf_counter()-began,
              'expected_rows_if_all_candidates_complete': 144, 'inference_rows': len(rows),
              'independent_initializations': 3, 'independent_test_populations': 2,
              'condition_views_are_correlated': True, 'all_candidates_completed': fit_result['all_six_candidates_completed']}
    write_json(output/'EVALUATION.json', result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('qualify', 'fit', 'evaluate'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.phase == 'qualify':
        seal(args.output)
        check_seal(args.output)
        result = qualify(args.output)
        if not result['passed']:
            raise ArithmeticError('qualification failed, all fitting remains blocked')
    elif args.phase == 'fit':
        result = fit(args.output)
    else:
        result = evaluate(args.output)
    print(json.dumps({'phase': args.phase, 'completed': True, 'output': str(args.output)}), flush=True)


if __name__ == '__main__':
    main()
