"""Independent row-wise replay of supplied field-study arrays and metrics."""

import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np


ABSOLUTE_TOLERANCE = 5e-9
RELATIVE_TOLERANCE = 5e-10


def _log_probabilities(values):
    values = np.asarray(values, dtype=np.float64)
    maximum = float(np.max(values))
    shifted = values - maximum
    denominator = float(np.sum(np.exp(shifted), dtype=np.float64))
    normalizer = math.log(denominator)
    return shifted - normalizer


def _hash_array(value):
    value = np.asarray(value)
    digest = hashlib.sha256()
    digest.update(str(value.dtype).encode())
    digest.update(json.dumps(list(value.shape)).encode())
    digest.update(np.ascontiguousarray(value).tobytes())
    return digest.hexdigest()


def _task_groups(ids):
    groups = {}
    for row, task in enumerate(np.asarray(ids).tolist()):
        groups.setdefault(int(task), []).append(row)
    return groups


def _task_average(values, groups):
    means = [math.fsum(float(values[row]) for row in rows) / len(rows)
             for rows in groups.values()]
    return math.fsum(means) / len(means)


class _Audit:
    def __init__(self):
        self.counts = {}
        self.failures = []
        self.failed_count = 0

    def check(self, group, ok, context):
        self.counts[group] = self.counts.get(group, 0) + 1
        if not bool(ok):
            self.failed_count += 1
            if len(self.failures) < 30:
                self.failures.append({'group': group, 'context': context})

    def close(self, group, actual, reported, context):
        try:
            valid = math.isfinite(float(actual)) and math.isfinite(float(reported))
            valid = valid and abs(float(actual) - float(reported)) <= (
                ABSOLUTE_TOLERANCE + RELATIVE_TOLERANCE * abs(float(reported)))
        except (TypeError, ValueError, OverflowError):
            valid = False
        self.check(group, valid, context)


def _replay_metrics(data, matrix, reported, audit, context):
    groups = _task_groups(data['task'])
    nll, parent_nll, kl, ideal_nll, ideal_kl, rho = [], [], [], [], [], []
    argmax_changes = 0
    for row in range(len(data['y'])):
        parent = data['z'][row].astype(np.float64)
        increment = matrix @ data['phi'][row, :matrix.shape[1]]
        ideal = parent + increment
        stored = ideal.astype(np.float32).astype(np.float64)
        lp0 = _log_probabilities(parent)
        lpi, lps = _log_probabilities(ideal), _log_probabilities(stored)
        p0 = np.exp(lp0)
        label = int(data['y'][row])
        parent_nll.append(float(-lp0[label]))
        nll.append(float(-lps[label]))
        ideal_nll.append(float(-lpi[label]))
        kl.append(float(np.sum(p0 * (lp0 - lps), dtype=np.float64)))
        ideal_kl.append(float(np.sum(p0 * (lp0 - lpi), dtype=np.float64)))
        rounding = float(np.max(np.abs(stored - ideal)))
        rho.append(rounding)
        argmax_changes += int(np.argmax(parent) != np.argmax(stored))
        audit.check('row_nll_rounding_envelope', abs(nll[-1] - ideal_nll[-1]) <= 2 * rounding + ABSOLUTE_TOLERANCE,
                    [context, row])
        audit.check('row_kl_rounding_envelope', abs(kl[-1] - ideal_kl[-1]) <= 2 * rounding + ABSOLUTE_TOLERANCE,
                    [context, row])
    delta = [a - b for a, b in zip(nll, parent_nll)]
    metrics = {'nll': _task_average(nll, groups), 'parent_nll': _task_average(parent_nll, groups),
               'delta_nll': _task_average(delta, groups), 'kl': _task_average(kl, groups),
               'argmax_changes': argmax_changes, 'rows': len(nll), 'tasks': len(groups),
               'maximum_logit_store_error': max(rho, default=0.)}
    for key, value in metrics.items():
        if key in ('argmax_changes', 'rows', 'tasks'):
            audit.check('aggregate_integer_metric', value == reported.get(key), [context, key])
        else:
            audit.close('aggregate_float_metric', value, reported.get(key), [context, key])
    supplied_rows = reported.get('task_rows', [])
    supplied_map = {int(row['task']): row for row in supplied_rows}
    audit.check('task_coverage', len(supplied_rows) == len(supplied_map) == len(groups)
                and set(supplied_map) == set(groups), context)
    task_rows = []
    for task, rows in sorted(groups.items()):
        one = {'task': task}
        for key, values in (('nll', nll), ('parent_nll', parent_nll), ('delta_nll', delta), ('kl', kl)):
            one[key] = math.fsum(values[row] for row in rows) / len(rows)
            audit.close('task_metric', one[key], supplied_map.get(task, {}).get(key), [context, task, key])
        task_rows.append(one)
    metrics.update({'task_rows': task_rows,
                    'ideal_f64_nll': _task_average(ideal_nll, groups),
                    'ideal_f64_kl': _task_average(ideal_kl, groups),
                    'task_weighted_nll_rounding_difference': _task_average([a - b for a, b in zip(nll, ideal_nll)], groups),
                    'task_weighted_kl_rounding_difference': _task_average([a - b for a, b in zip(kl, ideal_kl)], groups),
                    'formal_mean_rounding_bound': 2 * _task_average(rho, groups),
                    'formal_max_rounding_bound': 2 * max(rho, default=0.)})
    return metrics


def _replay_gradient(train, protection, matrix, info, audit, key):
    mu, gamma = float(info['fit']['mu']), float(info['fit']['gamma'])
    gradient = mu * matrix.copy()
    regularizer = .5 * mu * float(np.sum(matrix * matrix, dtype=np.float64))
    ce_sum, kl_sum = 0., 0.
    for split, data in (('train', train), ('protection', protection)):
        groups = _task_groups(data['task'])
        for rows in groups.values():
            weight = 1. / (len(groups) * len(rows))
            for row in rows:
                phi = data['phi'][row, :matrix.shape[1]]
                parent = data['z'][row].astype(np.float64)
                lp = _log_probabilities(parent + matrix @ phi)
                probability = np.exp(lp)
                if split == 'train':
                    label = int(data['y'][row])
                    ce_sum -= weight * float(lp[label])
                    probability[label] -= 1.
                    gradient += weight * np.outer(probability, phi)
                else:
                    lp0 = _log_probabilities(parent)
                    p0 = np.exp(lp0)
                    kl_sum += weight * float(np.sum(p0 * (lp0 - lp), dtype=np.float64))
                    gradient += gamma * weight * np.outer(probability - p0, phi)
    value = regularizer + ce_sum + gamma * kl_sum
    residual = float(np.linalg.norm(gradient))
    audit.close('gradient_objective', value, info['fit'].get('objective'), key)
    audit.close('gradient_l2_residual', residual, info['fit'].get('gradient_l2'), key)
    audit.check('gradient_finite', np.all(np.isfinite(gradient)), key)
    return {'mu': mu, 'gamma': gamma, 'objective': value, 'data_cross_entropy': ce_sum,
            'parent_protection_kl': kl_sum, 'regularization': regularizer,
            'gradient_l2': residual, 'gradient_array_sha256': _hash_array(gradient),
            'formal_parameter_error_bound': residual / mu,
            'formal_objective_gap_bound': residual * residual / (2 * mu),
            'gradient_elements': int(gradient.size),
            'reported_gradient_array_available': False,
            'meaning': 'Full gradient independently reconstructed; compared supplied objective and residual scalar, not an unavailable original gradient array.'}


def audit_study(datasets, matrices, evaluations, candidates, protocol):
    """Recalculate all supplied candidates and the fixed mu=.1 shared/autodiff fits."""
    started, cpu_started = time.perf_counter(), time.process_time()
    audit = _Audit()
    before = {}
    for split in ('train', 'protection', 'development', 'test'):
        data = datasets[split]
        rows = len(data['y'])
        shape_valid = (data['z'].ndim == data['phi'].ndim == 2 and data['y'].ndim == data['task'].ndim == 1
                       and len(data['z']) == len(data['phi']) == len(data['task']) == rows and rows > 0)
        audit.check('input_shape', shape_valid, split)
        if not shape_valid:
            raise ValueError('Cannot independently replay malformed arrays: ' + split)
        audit.check('input_dtype', data['z'].dtype == np.float32 and data['phi'].dtype == np.float64
                    and np.issubdtype(data['y'].dtype, np.integer) and np.issubdtype(data['task'].dtype, np.integer), split)
        audit.check('input_finite', np.all(np.isfinite(data['z'])) and np.all(np.isfinite(data['phi'])), split)
        audit.check('label_range', np.all(data['y'] >= 0) and np.all(data['y'] < data['z'].shape[1]), split)
        audit.check('feature_norm', np.max(np.linalg.norm(data['phi'], axis=1)) <= 1. + 1e-12, split)
        groups = _task_groups(data['task'])
        total = math.fsum(1. / (len(groups) * len(rows)) for rows in groups.values() for _ in rows)
        audit.close('task_weight_total', total, 1., split)
        for name in ('z', 'phi', 'y', 'task'):
            before[split + '/' + name] = _hash_array(data[name])
    metrics, gradients = {}, {}
    for key, matrix in matrices.items():
        valid_matrix = (matrix.ndim == 2 and matrix.shape[0] == datasets['train']['z'].shape[1]
                        and matrix.shape[1] in (1, datasets['train']['phi'].shape[1]))
        audit.check('matrix_shape', valid_matrix, key)
        audit.check('matrix_dtype_finite', matrix.dtype == np.float64 and np.all(np.isfinite(matrix)), key)
        if not valid_matrix:
            raise ValueError('Cannot independently replay malformed matrix: ' + key)
        before['matrix/' + key] = _hash_array(matrix)
        metrics[key] = {split: _replay_metrics(data, matrix, evaluations[key][split], audit, key + '/' + split)
                        for split, data in datasets.items()}
    selected = {'analytic_shared_mu_0.1': [], 'autodiff_shared_mu_0.1': []}
    for key, info in candidates.items():
        fit = info.get('fit', {})
        if 'mu' not in fit or float(fit['mu']) != .1 or key not in matrices:
            continue
        if matrices[key].shape[1] != datasets['train']['phi'].shape[1]:
            continue
        if info.get('family') == 'shared' and fit.get('method') == 'analytic_gradient_scipy_lbfgsb':
            selected['analytic_shared_mu_0.1'].append(key)
        if fit.get('method') == 'torch_autodiff_lbfgs':
            selected['autodiff_shared_mu_0.1'].append(key)
    for role, keys in selected.items():
        audit.check('fixed_gradient_arm_present', len(keys) == 1, {'role': role, 'keys': keys})
        for key in keys:
            audit.check('fixed_gradient_protection_weight', float(candidates[key]['fit']['gamma']) == 1., key)
            gradients[key] = _replay_gradient(datasets['train'], datasets['protection'], matrices[key], candidates[key], audit, key)
    after = {split + '/' + name: _hash_array(data[name]) for split, data in datasets.items()
             for name in ('z', 'phi', 'y', 'task')}
    after.update({'matrix/' + key: _hash_array(matrix) for key, matrix in matrices.items()})
    for key, identity in before.items():
        audit.check('arrays_unchanged', after.get(key) == identity, key)
    return {'schema': 'pft.shared-field.independent-array-study.20261222.v1', 'completed': True,
            'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'protocol_canonical_sha256': hashlib.sha256(json.dumps(protocol, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
            'numpy': np.__version__, 'model_calls': 0, 'sample_draws': 0, 'fitting_calls': 0,
            'implementation': 'Independent row-wise max/log/sumexp and outer-product gradients; no imports of objective or fit.',
            'absolute_comparison_tolerance': ABSOLUTE_TOLERANCE,
            'relative_comparison_tolerance': RELATIVE_TOLERANCE,
            'all_checks_passed': audit.failed_count == 0, 'check_count': sum(audit.counts.values()),
            'checks_by_group': audit.counts, 'failed_check_count': audit.failed_count,
            'failed_check_examples': audit.failures, 'array_identities': before,
            'recomputed_metrics': metrics, 'recomputed_gradients': gradients,
            'wall_seconds': time.perf_counter() - started,
            'cpu_seconds': time.process_time() - cpu_started,
            'limits': ['In-process independent implementation on supplied arrays; does not reconstruct original model hidden states.',
                       'Checks do not establish article sampling independence, selection timing, or task-transfer confidence.',
                       'Row-wise and batched floating-point reduction order may differ; metric comparisons use declared tolerances.',
                       'The 2*rho bounds are real-arithmetic envelopes with numerical diagnostics, not interval enclosures.',
                       'This function makes no claim that all supplied development/test arrays are retained in exported artifacts.']}
