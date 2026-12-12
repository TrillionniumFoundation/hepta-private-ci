"""Failure-directed, predeclared nuisance views and frozen-feature ridge heads."""
import time

import numpy as np

from run_attribution import data, normalize, predict


CONDITIONS = ('id', 'amplitude', 'timing', 'distractor', 'half_step', 'quarter_step')
EVAL_CONDITIONS = CONDITIONS + ('eighth_step',)
LAMBDAS = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1.)


def views(seed, count, include_eighth=False):
    original, target = data(seed, count)
    amplitude = original.copy()
    amplitude[:, :, (0, 2)] *= 1.5
    rng = np.random.default_rng(seed+1000000)
    timing = np.zeros_like(original)
    a = original[:, 0, 0]
    b = original[np.arange(count), np.argmax(original[:, :, 3], axis=1), 2]
    query = original[:, -1, 4]
    first = rng.integers(0, 5, count)
    second = rng.integers(12, 25, count)
    ask = rng.integers(29, 36, count)
    for i in range(count):
        timing[i, first[i]:first[i]+4, 0] = a[i]
        timing[i, first[i]:first[i]+4, 1] = 1.
        timing[i, second[i]:second[i]+4, 2] = b[i]
        timing[i, second[i]:second[i]+4, 3] = 1.
        timing[i, ask[i]:, 4] = query[i]
    noise = original.copy()
    noise[:, :, (0, 2)] += np.random.default_rng(seed+2000000).normal(0, .03, (count, 40, 2))
    result = {'id': (original, target, .025), 'amplitude': (amplitude, 1.5*target, .025),
              'timing': (timing, target, .025), 'distractor': (noise, target, .025),
              'half_step': (np.repeat(original, 2, axis=1), target, .0125),
              'quarter_step': (np.repeat(original, 4, axis=1), target, .00625)}
    if include_eighth:
        result['eighth_step'] = (np.repeat(original, 8, axis=1), target, .003125)
    return result


def fit_head(train, targets, validation, validation_targets):
    """Minimize mean training squared error; select by worst validation NMSE.

    This is eight ordinary ridge fits and validation selection, not an exact
    minimax solver. Six views share each latent label; they are not independent.
    """
    if train.shape != (6, 256, 24) or validation.shape != (6, 128, 24):
        raise ValueError('predeclared latent counts and view dimensions required')
    if targets.shape != (6, 256) or validation_targets.shape != (6, 128):
        raise ValueError('predeclared target dimensions required')
    if any(not np.isfinite(v).all() for v in (train, validation, targets, validation_targets)):
        raise ValueError('finite features and targets required')
    if train.dtype != np.float32 or validation.dtype != np.float32:
        raise TypeError('actual FP32 encoder features required')
    ft, fv = train.reshape(-1, 24), validation.reshape(-1, 24)
    y, yv = targets.reshape(-1), validation_targets.reshape(-1)
    mean, std = ft.astype(float).mean(0), ft.astype(float).std(0)
    center, scale = mean.astype(np.float32), np.where(std == 0, 1., std).astype(np.float32)
    zt, zv = normalize(ft, center, scale), normalize(fv, center, scale)
    design = np.column_stack([zt.astype(float), np.ones(len(zt))])
    penalty = np.diag(np.r_[np.ones(24), 0.])
    denominator = np.mean(validation_targets**2, axis=1)
    if np.any(denominator <= 0):
        raise ValueError('zero validation normalization denominator')
    records, all_weights, all_validation = [], [], []
    best, selected = float('inf'), None
    for index, lam in enumerate(LAMBDAS):
        start = time.perf_counter()
        augmented = np.vstack([design, np.sqrt(len(y)*lam)*penalty])
        weights64 = np.linalg.lstsq(augmented, np.r_[y, np.zeros(25)], rcond=None)[0]
        weights = weights64.astype(np.float32)
        pt, pv = predict(zt, weights), predict(zv, weights)
        if not np.isfinite(pt).all() or not np.isfinite(pv).all():
            raise ArithmeticError('nonfinite actual FP32 head')
        errors = np.mean((pv.reshape(6, 128).astype(float)-validation_targets)**2, axis=1)
        score = float(np.max(errors/denominator))
        records.append({'lambda': lam, 'validation_condition_mse': errors.tolist(),
                        'validation_condition_nmse': (errors/denominator).tolist(),
                        'worst_validation_nmse': score,
                        'training_mse': float(np.mean((pt.astype(float)-y)**2)),
                        'normalized_weight_norm': float(np.linalg.norm(weights[:-1].astype(float))),
                        'raw_feature_weight_norm': float(np.linalg.norm(weights[:-1].astype(float)/scale)),
                        'seconds': time.perf_counter()-start})
        all_weights.append(weights)
        all_validation.append(pv.reshape(6, 128))
        if score < best:
            best, selected = score, index
    spectrum = np.linalg.svd(design, compute_uv=False)
    return {'weights': all_weights[selected], 'center': center, 'scale': scale,
            'grid_weights': np.asarray(all_weights), 'grid_validation_predictions': np.asarray(all_validation),
            'selected_index': selected, 'grid': records, 'design_singular_values': spectrum.tolist(),
            'validation_zero_mse': denominator.tolist(), 'head_solver': 'FP64 least squares on FP32 features',
            'prediction_dtype': 'float32', 'selection_objective': 'max of six validation condition NMSEs'}
