"""Two frozen TRAIN-only augmented-readout proposals with exact stored-data checks."""
from fractions import Fraction
from pathlib import Path
import gzip
import hashlib
import io
import json
import math
import os
import platform
import time
import traceback
import zipfile

import numpy as np
import scipy
from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'actual-v32-v1' / 'science'
TRAIN_SHA = '7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9'
R3_SHA = '9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4'
SEEDS = [12010000, 12010004, 12010007, 12010010]
EXTRA_COLUMNS = ('unknown_bayes', 'clock_gate', 'majority', 'last')
DIMENSION = 28
STAGE = 'not_started'
LP_ATTEMPTS = 0


def json_value(value):
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, np.ndarray):
        return json_value(value.tolist())
    if isinstance(value, (list, tuple)):
        return [json_value(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(float(value)) else {'nonfinite': str(value)}
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError(type(value).__name__)


def retain_json(name, value):
    with (OUT / name).open('x') as f:
        json.dump(json_value(value), f, indent=2, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def retain_array(name, value):
    with (OUT / name).open('xb') as f:
        np.save(f, value, allow_pickle=False)
        f.flush()
        os.fsync(f.fileno())


def q(value):
    return Fraction.from_float(float(value))


def lower(value):
    x = float(value)
    return math.nextafter(x, -math.inf) if q(x) > value else x


def upper(value):
    x = float(value)
    return math.nextafter(x, math.inf) if q(x) < value else x


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build_problem(name, rows, prior, saved):
    h = np.asarray([r['features'][name] for r in rows], dtype=np.float64)
    labels = np.asarray([r['label'] for r in rows], dtype=np.int64)
    static = np.asarray([r['kind'] == 'static' for r in rows])
    assert h.shape == (384, 24) and np.isfinite(h).all()
    assert prior.dtype == np.dtype('<f4') and prior.shape == (2, 24)
    assert np.array_equal(prior[0], -prior[1])
    old_values = h @ prior.astype(np.float64).T
    old_scores = old_values[:, 1] - old_values[:, 0]
    old_labels = np.where(old_scores > 0, 1, -1)
    correct = static & (old_labels == labels)
    selected = [i for i, r in enumerate(rows) if r['kind'] == 'static' and r['seed'] in SEEDS]
    assert len(selected) == 8 and np.all(old_labels[selected] != labels[selected])
    indices = [i for i in range(384) if i in selected or not static[i] or correct[i]]
    signs = [int(labels[i] if i in selected else old_labels[i]) for i in indices]
    margins = [.0001 if i in selected else max(.05 * abs(float(old_scores[i])), .0001) for i in indices]
    rms = np.sqrt(np.maximum(np.mean(h * h, axis=0), 1e-12))
    assert indices == saved['constraint_row_indices'] and len(indices) == 354
    assert signs == saved['constraint_signs'] and margins == saved['required_margins']
    assert [rows[i]['row_id'] for i in indices] == saved['constraint_row_ids']
    assert selected == saved['selected_target_row_indices'] and saved['selected_seeds'] == SEEDS
    assert np.array_equal(rms, saved['rms'])
    belief = np.asarray([r['scores']['unknown_bayes'] for r in rows], dtype=np.float64)
    assert np.isfinite(belief).all() and np.max(np.abs(belief)) <= 1
    extras = np.asarray([[row['scores'][column] for column in EXTRA_COLUMNS] for row in rows], dtype=np.float64)
    assert extras.shape == (384, 4) and np.isfinite(extras).all()
    extra_scales = [math.sqrt(max(float(np.mean(extras[:, j] * extras[:, j])), 1e-12)) for j in range(4)]
    x = np.column_stack((h, extras))
    scale = np.append(rms, extra_scales)
    w0 = np.append(prior[1].astype(np.float64) - prior[0].astype(np.float64), np.zeros(4))
    assert x.shape == (384, DIMENSION) and scale.shape == w0.shape == (DIMENSION,)
    a = x[indices] * np.asarray(signs)[:, None]
    exact_a = [[q(v) for v in row] for row in a]
    exact_w0 = [q(v) for v in w0]
    exact_rhs = [q(m) - sum(v * w for v, w in zip(row, exact_w0)) for m, row in zip(margins, exact_a)]
    return dict(x=x, scale=scale, w0=w0, a=a, exact_a=exact_a, exact_rhs=exact_rhs,
                indices=indices, signs=signs, margins=margins, selected=selected,
                labels=labels, static=static, old_labels=old_labels, correct=correct,
                belief=belief, prior=prior)


def exact_dual(problem, marginals):
    raw = np.maximum(-np.asarray(marginals, dtype=np.float64), 0.)
    assert raw.shape == (354,) and np.isfinite(raw).all()
    lam = [q(v) for v in raw]
    a = problem['exact_a']
    scales = [q(v) for v in problem['scale']]
    proj = [sum(row[j] * v for row, v in zip(a, lam)) for j in range(DIMENSION)]
    factor = max([Fraction(1)] + [abs(v) / s for v, s in zip(proj, scales)])
    slack = [s - abs(v / factor) for s, v in zip(scales, proj)]
    assert min(slack) >= 0
    value = sum(v * rhs for v, rhs in zip(lam, problem['exact_rhs'])) / factor
    return {'raw_nonnegative_multipliers': raw.tolist(), 'normalization_exact': str(factor),
            'lower_bound_exact': str(value), 'lower_bound_rounded_down': lower(value),
            'minimum_exact_dual_slack': str(min(slack)), 'all_dual_constraints_exact': True,
            'budget_four_excluded_for_fixed_augmented_problem': value > 4,
            'margin_problem': 'original required margins, not 1.1 construction margins'}


def compare_predictions(rows, labels, old, new):
    out = {}
    for kind in ('static', 'markov', 'forced'):
        ids = [i for i, r in enumerate(rows) if r['kind'] == kind]
        assert len(ids) == 128
        out[kind] = {'rows': len(ids), 'independent_pairs': 64,
                     'prior_correct': int(np.sum(old[ids] == labels[ids])),
                     'candidate_correct': int(np.sum(new[ids] == labels[ids])),
                     'changed_prior_predictions': int(np.sum(new[ids] != old[ids])),
                     'repairs': int(np.sum((old[ids] != labels[ids]) & (new[ids] == labels[ids]))),
                     'losses': int(np.sum((old[ids] == labels[ids]) & (new[ids] != labels[ids])))}
    return out


def inspect_stored(problem, field, rows):
    assert field.shape == (2, DIMENSION) and field.dtype == np.dtype('<f4')
    assert np.isfinite(field).all() and np.array_equal(field[0], -field[1])
    effective = [q(field[1, j]) - q(field[0, j]) for j in range(DIMENSION)]
    cost = sum(q(s) * abs(w - q(old)) for s, w, old in zip(problem['scale'], effective, problem['w0']))
    values = problem['x'] @ field.astype(np.float64).T
    scores = values[:, 1] - values[:, 0]
    assert np.isfinite(scores).all()
    unit = Fraction(1, 2**53)
    gamma = (2 * DIMENSION + 3) * unit / (1 - (2 * DIMENSION + 3) * unit)
    epsilon = Fraction(4 * DIMENSION, 2**1074)
    rows_checked = []
    for i, sign, margin in zip(problem['indices'], problem['signs'], problem['margins']):
        exact = sum(q(h) * w for h, w in zip(problem['x'][i], effective))
        magnitude = sum(abs(q(problem['x'][i, j]) * q(field[k, j])) for j in range(DIMENSION) for k in (0, 1))
        error = gamma * magnitude + epsilon
        signed = sign * exact - error
        observed_error_pass = abs(q(scores[i]) - exact) <= error
        rows_checked.append({'row_index': i, 'signed_lower_rounded_down': lower(signed),
                             'required_margin': margin, 'strict_margin_pass': signed >= q(margin),
                             'observed_dot_error_in_bound': observed_error_pass})
    margin_pass = all(v['strict_margin_pass'] for v in rows_checked)
    error_pass = all(v['observed_dot_error_in_bound'] for v in rows_checked)
    budget_pass = cost <= 4
    predictions = np.where(scores > 0, 1, -1)
    return {'field_sha256': sha(field.tobytes()), 'shape': [2, DIMENSION], 'dtype': '<f4',
            'exact_weighted_l1_cost': str(cost), 'weighted_l1_cost_rounded_up': upper(cost),
            'all_strict_margins_pass': margin_pass, 'all_observed_errors_in_bound': error_pass,
            'budget_four_pass': budget_pass, 'accepted_fixed_training_problem': margin_pass and budget_pass and error_pass,
            'row_checks': rows_checked,
            'training': compare_predictions(rows, problem['labels'], problem['old_labels'], predictions),
            'selected_errors_after': int(np.sum(predictions[problem['selected']] != problem['labels'][problem['selected']])),
            'old_correct_static_lost': int(np.sum(predictions[problem['correct']] != problem['old_labels'][problem['correct']])),
            'dynamic_predictions_changed': int(np.sum(predictions[~problem['static']] != problem['old_labels'][~problem['static']])),
            'scope': 'stored binary feature rows and F32 field; not upstream feature execution or unseen tasks'}


def main():
    global STAGE, LP_ATTEMPTS
    start = time.monotonic_ns()
    OUT.mkdir(exist_ok=False)
    STAGE = 'input_preflight'
    raw = (ROOT / 'inputs/TASK_EDIT_RESULTS.zip').read_bytes()
    saved_bytes = (ROOT / 'inputs/REACHABILITY_RESULT.original.json').read_bytes()
    assert sha(raw) == TRAIN_SHA and sha(saved_bytes) == R3_SHA
    saved = json.loads(saved_bytes)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        train_bytes = z.read('results/TRAIN_EPISODES.jsonl.gz')
        prior_bytes = z.read('results/FIELDS.npz')
    rows = [json.loads(line) for line in gzip.decompress(train_bytes).splitlines()]
    assert len(rows) == 384 and all(r['split'] == 'train' for r in rows)
    assert len({row['row_id'] for row in rows}) == 384
    assert sha(train_bytes) == saved['training_member_sha256']
    result = {'schema': 'a053.augmented-causal-history-training-budget.v32',
              'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
              'source_snapshot': '262c60a466afea693a9f62fbd78ac3e319be8752',
              'input_archive_sha256': TRAIN_SHA, 'original_r3_sha256': R3_SHA,
              'decoded_members': ['results/TRAIN_EPISODES.jsonl.gz', 'results/FIELDS.npz'],
              'decoded_calibration_or_heldout': False, 'training_rows': 384, 'independent_pairs': 192,
              'new_model_calls': 0, 'new_bayes_replays': 0, 'new_seeds': 0,
              'actual_lp_calls': 0, 'probes': {}, 'ordinary_adoption': False, 'unseen_retention': False}
    fields = {}
    with np.load(io.BytesIO(prior_bytes), allow_pickle=False) as prior_archive:
        problems = {name: build_problem(name, rows, prior_archive[name + '_prior'], saved['probes'][name])
                    for name in ('hcsn', 'ewma')}
        retain_json('PREFLIGHT.json', {'all_original_constraints_match': True,
                    'input_archive_sha256': sha(raw), 'original_r3_sha256': sha(saved_bytes),
                    'training_rows': len(rows), 'constraints_each': 354,
                    'new_model_calls': 0, 'lp_attempts_before_preflight': LP_ATTEMPTS})
        for name in ('hcsn', 'ewma'):
            problem = problems[name]
            n = DIMENSION
            scaled = problem['a'] / problem['scale']
            rhs = 1.1 * np.asarray(problem['margins']) - problem['a'] @ problem['w0']
            options = {'presolve': True, 'maxiter': 10000, 'time_limit': 10.,
                       'dual_feasibility_tolerance': 1e-9, 'primal_feasibility_tolerance': 1e-9}
            before = time.monotonic_ns()
            result['actual_lp_calls'] += 1
            LP_ATTEMPTS += 1
            STAGE = name + '_lp_in_progress'
            retain_json(name + '.LP_STARTED.json', {'name': name, 'lp_attempt_number': LP_ATTEMPTS,
                        'method': 'highs-ds', 'options': options, 'monotonic_ns': before})
            lp_clock = time.monotonic_ns()
            fit = linprog(np.ones(2 * n), A_ub=np.column_stack((-scaled, scaled)),
                          b_ub=-rhs, bounds=(0., None), method='highs-ds', options=options)
            lp_seconds = (time.monotonic_ns() - lp_clock) / 1e9
            STAGE = name + '_lp_returned'
            retain_json(name + '.LP_RETURNED.json', {'name': name, 'lp_attempt_number': LP_ATTEMPTS,
                        'lp_seconds': lp_seconds, 'optimizer_result': dict(fit)})
            row = {'name': name + '+stored_causal_history', 'lp_calls': 1, 'lp_status': int(fit.status),
                   'lp_success': bool(fit.success), 'lp_message': str(fit.message),
                   'lp_iterations': None if fit.nit is None else int(fit.nit), 'lp_seconds': lp_seconds,
                   'solver_options': options, 'constraints': 354, 'features': DIMENSION, 'extra_columns': list(EXTRA_COLUMNS),
                   'row_indices': problem['indices'], 'row_ids': [rows[i]['row_id'] for i in problem['indices']],
                   'signs': problem['signs'], 'required_margins': problem['margins'],
                   'scale': problem['scale'].tolist(), 'effective_prior': problem['w0'].tolist(),
                   'standalone_belief_training': compare_predictions(rows, problem['labels'], problem['old_labels'],
                                              np.where(problem['belief'] > 0, 1, -1))}
            if fit.success:
                assert np.isfinite(fit.x).all() and np.isfinite(fit.fun)
                effective = problem['w0'] + (fit.x[:n] - fit.x[n:]) / problem['scale']
                field = np.asarray([-effective / 2, effective / 2], dtype='<f4')
                retain_array(name + '.PROPOSED_FIELD.npy', field)
                STAGE = name + '_stored_field_retained'
                row['construction_margin_float_objective'] = float(fit.fun)
                row['exact_original_margin_dual'] = exact_dual(problem, fit.ineqlin.marginals)
                row['stored_check'] = inspect_stored(problem, field, rows)
                fields[name + '_augmented'] = field
                fields[name + '_prior'] = np.column_stack((problem['prior'], np.zeros((2, 4), dtype='<f4')))
            else:
                row['stored_check'] = None
                row['exact_original_margin_dual'] = None
                row['strict_budget_infeasibility_claimed'] = False
            result['probes'][name] = row
            STAGE = name + '_strict_checks_complete'
            retain_json(name + '.STRICT_CHECKS.json', row)
    with (OUT / 'FIELDS.npz').open('xb') as f:
        np.savez(f, **fields)
        f.flush()
        os.fsync(f.fileno())
    result['field_archive_sha256'] = sha((OUT / 'FIELDS.npz').read_bytes())
    result['runtime_seconds'] = (time.monotonic_ns() - start) / 1e9
    result['experiment_complete'] = result['actual_lp_calls'] == 2
    retain_json('RESULTS.json', result)
    STAGE = 'complete'
    print(json.dumps({'actual_lp_calls': result['actual_lp_calls'], 'new_model_calls': 0,
          'seconds': result['runtime_seconds'], 'probes': {k: {'status': v['lp_status'],
          'dual_lower': None if v['exact_original_margin_dual'] is None else v['exact_original_margin_dual']['lower_bound_rounded_down'],
          'stored_cost': None if v['stored_check'] is None else v['stored_check']['weighted_l1_cost_rounded_up'],
          'accepted': False if v['stored_check'] is None else v['stored_check']['accepted_fixed_training_problem']}
          for k, v in result['probes'].items()}}), flush=True)


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        if OUT.is_dir():
            retain_json('FAILURE.json', {'stage': STAGE, 'lp_attempts': LP_ATTEMPTS,
                        'error_type': type(error).__name__, 'error': str(error),
                        'traceback': traceback.format_exc(), 'retry_performed': False})
        raise
