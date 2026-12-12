"""Training-only diagnostics; no validation/holdout members or new fits.

Reads explicit training array members and initial/final parameters only.  SVD
span residuals are diagnostics of existing representations; no candidate head
is solved, updated, selected or emitted.  Finite differences perturb only the
first 32 already archived training inputs.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np

BASE = Path('/workspace/scratch/37ba4b5281ae')
REPO = BASE / 'hcsn-research'
SOURCE = REPO / 'qualification/hcsn_continuation_20261207/moving_boundary_task'
ARCHIVE = SOURCE.parent / 'moving_boundary_results'
SEEDS = (870211, 870217, 870223)
ARMS = ('moving_boundary', 'current_control')
RIDGES = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.)
ACCESSED = []


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def member(archive, name, filename):
    if 'validation' in name or 'selected' in name:
        raise AssertionError('forbidden diagnostic member')
    ACCESSED.append(filename + ':' + name)
    return archive[name].copy()


def spectrum(features, target):
    x = (features - features.mean(0)) / np.sqrt(len(features))
    yc = (target - target.mean()) / np.sqrt(len(target))
    u, s, _ = np.linalg.svd(x, full_matrices=False)
    projection = u.T @ yc
    rank_tolerance = np.finfo(float).eps * max(x.shape) * s[0]
    rank = int(np.count_nonzero(s > rank_tolerance))
    zero = float(np.mean(target**2))
    floor = max(0., float(yc @ yc - projection[:rank] @ projection[:rank])) / zero
    # A valid relaxed lower bound: each singular coefficient alone cannot use
    # more than the whole B budget.  It is deliberately weaker than an optimum.
    per_mode_remainder = np.maximum(np.abs(projection[:rank]) - 1000. * s[:rank], 0.)
    budget_floor = (max(0., float(yc @ yc - projection[:rank] @ projection[:rank])) +
                    float(per_mode_remainder @ per_mode_remainder)) / zero
    return {'rank': rank, 'rank_tolerance': float(rank_tolerance),
            'singular_values_Xc_over_sqrt_n': s.tolist(),
            'condition_number': float(s[0] / s[-1]) if s[-1] else None,
            'target_energy_fraction_by_mode': (projection**2 / zero).tolist(),
            'unrestricted_span_nmse_floor': floor,
            'B1000_relaxed_nmse_lower_bound': budget_floor,
            'raw_feature_std': features.std(0).tolist(),
            'feature_covariance_trace': float(np.sum(s*s))}


def sensitivity(model, parameters, inputs):
    x = inputs[:32]
    query = x[:, -1, 4]
    answer = {}
    for label, channel, mask, relevant in (('first_value', 0, 1, query < 0),
                                          ('second_value', 2, 3, query > 0)):
        h = 1e-4
        xp, xm = x.copy(), x.copy()
        xp[:, :, channel] += h * x[:, :, mask]
        xm[:, :, channel] -= h * x[:, :, mask]
        derivative = (model.forward(parameters, xp)['features'] -
                      model.forward(parameters, xm)['features']) / (2 * h)
        norms = np.linalg.norm(derivative, axis=1)
        needed = np.divide(1., norms[relevant], out=np.full(np.count_nonzero(relevant), np.inf),
                           where=norms[relevant] > 0)
        answer[label] = {'training_examples': len(x), 'queried_examples': int(relevant.sum()),
                         'feature_derivative_norm_median': float(np.median(norms)),
                         'feature_derivative_norm_minimum': float(norms.min()),
                         'feature_derivative_norm_maximum': float(norms.max()),
                         'queried_examples_B1000_max_output_derivative_below_one': int(np.sum(1000. * norms[relevant] < 1.)),
                         'necessary_norm_for_unit_local_target_derivative_median': float(np.median(needed)),
                         'necessary_norm_for_unit_local_target_derivative_maximum': float(np.max(needed))}
    return answer


def query_gating_sensitivity(model, parameters, inputs):
    x = inputs[:32]
    response = {}
    for label, channel, mask in (('first_value', 0, 1), ('second_value', 2, 3)):
        by_step = {}
        for h in (1e-3, 1e-4):
            derivatives = []
            for query in (-1., 1.):
                xp, xm = x.copy(), x.copy()
                xp[:, :, 4] = query * (x[:, :, 4] != 0)
                xm[:, :, 4] = xp[:, :, 4]
                xp[:, :, channel] += h * x[:, :, mask]
                xm[:, :, channel] -= h * x[:, :, mask]
                derivatives.append((model.forward(parameters, xp)['features'] -
                                    model.forward(parameters, xm)['features']) / (2 * h))
            difference = derivatives[1] - derivatives[0]
            norms = np.linalg.norm(difference, axis=1)
            required = 1. / norms
            by_step[str(h)] = {'query_contrast_feature_derivative_norm_median': float(np.median(norms)),
                              'query_contrast_feature_derivative_norm_maximum': float(norms.max()),
                              'necessary_raw_norm_for_unit_query_gate_median': float(np.median(required)),
                              'necessary_raw_norm_for_unit_query_gate_minimum': float(required.min()),
                              'B1000_insufficient_for_unit_local_query_gate_examples': int(np.sum(norms * 1000. < 1.))}
        response[label] = by_step
    return response


def main():
    began = time.perf_counter()
    spec = importlib.util.spec_from_file_location('vp_diagnostic_moving_model', SOURCE / 'model.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records, input_hashes = [], {}
    for seed in SEEDS:
        data_path = ARCHIVE / f'data_{seed}.npz'
        input_hashes[data_path.name] = sha(data_path)
        with np.load(data_path, allow_pickle=False) as data:
            x = member(data, 'train_x', data_path.name)
            y = member(data, 'train_y', data_path.name)
        for arm in ARMS:
            path = ARCHIVE / f'candidate_{seed}_{arm}.npz'
            input_hashes[path.name] = sha(path)
            model = module.Network(arm, geometry_path=SOURCE / 'geometry.npz')
            with np.load(path, allow_pickle=False) as saved:
                original_features = member(saved, 'initial_train_features', path.name)
                checkpoint_prediction = member(saved, 'checkpoint_train_prediction', path.name)
                objectives = member(saved, 'training_regularized_objective_before_step', path.name)
                block_gradients = member(saved, 'parameter_block_gradient_norms', path.name)
                grid_weight = member(saved, 'frozen_grid_weights', path.name)
                grid_prediction = member(saved, 'frozen_grid_train_prediction', path.name)
                phases = {}
                for phase in ('initial', 'final'):
                    parameters = {key: member(saved, phase + '_' + key, path.name)
                                  for key in module.TRAINABLE + ('center', 'scale')}
                    run = model.forward(parameters, x)
                    if phase == 'initial':
                        if not np.allclose(run['features'], original_features, atol=1e-14, rtol=1e-13):
                            raise AssertionError('archived initial training features do not replay')
                        scale = parameters['scale']
                    raw_head = parameters['readout'] / parameters['scale']
                    phases[phase] = {'representation': spectrum(run['features'], y),
                        'actual_training_nmse': float(np.mean((run['prediction'] - y)**2) / np.mean(y*y)),
                        'normalized_head_norm': float(np.linalg.norm(parameters['readout'])),
                        'raw_head_norm': float(np.linalg.norm(raw_head)),
                        'readout_normalization_floor_count': int(np.sum(parameters['scale'] == .001)),
                        'feature_sensitivity': sensitivity(model, parameters, x),
                        'query_gating_sensitivity': query_gating_sensitivity(model, parameters, x),
                        'mass_error': run['mass_error'], 'minimum_state': run['minimum_state'],
                        'max_log_boundary_motion': run['max_log_boundary_motion'],
                        'events_per_cell': run['events_per_cell']}
            row = {'seed': seed, 'arm': arm, **phases,
                   'training_checkpoint_nmse': (np.mean((checkpoint_prediction-y)**2, axis=1)/np.mean(y*y)).tolist(),
                   'first_and_last_regularized_objective': [float(objectives[0]), float(objectives[-1])],
                   'gradient_norm_max_by_block': dict(zip(module.TRAINABLE, block_gradients.max(0).tolist())),
                   'gradient_norm_median_by_block': dict(zip(module.TRAINABLE, np.median(block_gradients, axis=0).tolist())),
                   'steps_global_gradient_norm_above_one': int(np.sum(np.linalg.norm(block_gradients,axis=1)>1)),
                   'existing_frozen_grid_training': [
                       {'lambda_normalized': ridge,
                        'training_nmse': float(np.mean((prediction-y)**2)/np.mean(y*y)),
                        'raw_head_norm': float(np.linalg.norm(weight[:-1]/scale))}
                       for ridge, weight, prediction in zip(RIDGES, grid_weight, grid_prediction, strict=True)]}
            records.append(row)
            print(json.dumps({'seed': seed, 'arm': arm,
                  'initial_nmse': row['initial']['actual_training_nmse'],
                  'final_nmse': row['final']['actual_training_nmse'],
                  'initial_condition': row['initial']['representation']['condition_number'],
                  'final_condition': row['final']['representation']['condition_number'],
                  'initial_B1000_relaxed_floor': row['initial']['representation']['B1000_relaxed_nmse_lower_bound'],
                  'final_B1000_relaxed_floor': row['final']['representation']['B1000_relaxed_nmse_lower_bound']}), flush=True)
    result = {'training_only': True, 'new_fit_or_parameter_update': False,
              'validation_or_holdout_members_read': False,
              'semantics': 'Initial/final encoder replay on existing training samples; SVD projections and input finite differences diagnose representation, without solving or emitting a new candidate head.',
              'records': records, 'members_read': ACCESSED, 'input_file_sha256': input_hashes,
              'source_sha256': {name: sha(SOURCE/name) for name in ('model.py','geometry.npz')},
              'diagnostic_source_sha256': sha(Path(__file__)),
              'seconds': time.perf_counter() - began}
    output = Path(__file__).with_name('TRAIN_ONLY_DIAGNOSIS.json')
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'output': str(output), 'seconds': result['seconds'], 'training_only': True}))


if __name__ == '__main__':
    main()
