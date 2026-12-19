"""Independent read-only audit of convergence traces, parameters and heldout scores."""
import os
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import time
import collections
import numpy as np
from scipy.special import logsumexp

START = time.perf_counter()
ROOT = Path('/home/qian-qi/wsp-public-20261204/frozen_readout_convergence_v2')
PINS = {'PLAN.json': 'df6018777ff48edd24a6f91a3856616d7f34e5d5bd4b3bd5dc94be84e37369be',
        'FIT_RESULT.json': '01a567922f1ea189b786180e3c8d8e6c0a195bd82db18307e7fddc6ea613a3b1',
        'SELECTION_SEAL.json': '55e63d5ccd03fe90dcb8281f795f549c821328d3cc5de028dfb99457e5e61cc9',
        'TEST_RESULT.json': 'bc02ec686dc1f1716813bdccfa261201d4c6c69409ae43753632a12540e07146'}
FILES, CACHE = {}, {}
MAX = {k: 0.0 for k in ('metric', 'objective', 'raw_gradient', 'coordinate_gradient', 'trace_gradient',
                       'trace_objective', 'trace_objective_increase', 'test_score')}
COUNTS = {'candidates': 0, 'train_metrics': 0, 'validation_metrics': 0, 'trace_accepted_iterations': 0,
          'unique_test_heads': 0, 'canonical_test_role_rows': 0, 'test_class_mismatches': 0,
          'primary_changed_test_predictions': 0, 'primary_new_only_correct': 0, 'primary_old_only_correct': 0}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(pin):
    raw = Path(pin['path']).read_bytes()
    assert sha(raw) == pin['sha256']
    if 'bytes' in pin:
        assert len(raw) == pin['bytes']
    FILES[pin['path']] = {'sha256': sha(raw), 'bytes': len(raw)}
    return raw


def array(desc):
    key = desc['path'], desc['sha256']
    if key not in CACHE:
        value = np.load(io.BytesIO(read(desc)), allow_pickle=False)
        p = desc['payload']
        assert value.shape == tuple(p['shape']) and value.dtype.str == p['dtype_str']
        assert value.nbytes == p['bytes'] and sha(value.tobytes(order='C')) == p['sha256']
        assert np.isfinite(value).all()
        CACHE[key] = value
    return CACHE[key]


def norm_error(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float(np.max(abs(a - b)) / max(1.0, float(abs(a).max()), float(abs(b).max())))


def metric(score, y, reported):
    pred = score.argmax(axis=1)
    confusion = np.zeros((12, 12), dtype=np.int64)
    np.add.at(confusion, (y, pred), 1)
    assert confusion.tolist() == reported['confusion'] and int(np.trace(confusion)) == reported['correct']
    denominator = confusion.sum(0) + confusion.sum(1)
    f1 = [2 * confusion[k, k] / denominator[k] if denominator[k] else 0.0 for k in range(12)]
    lp = score - logsumexp(score, axis=1)[:, None]
    probability = np.exp(lp)
    calculated = {'accuracy': float(np.trace(confusion) / len(y)), 'macro_f1': float(np.mean(f1)),
                  'nll': float(-lp[np.arange(len(y)), y].mean()),
                  'brier': float(((probability * probability).sum(1) - 2 * probability[np.arange(len(y)), y] + 1).mean())}
    for name, value in calculated.items():
        difference = norm_error(value, reported[name])
        MAX['metric'] = max(MAX['metric'], difference)
        assert difference <= 1e-10
    return pred


def objective_gradient(X, y, W, b, lam):
    score = np.einsum('nd,dk->nk', X, W) + b
    lp = score - logsumexp(score, axis=1)[:, None]
    value = float(-lp[np.arange(len(y)), y].mean() + lam * np.sum(W * W) / 2)
    p = np.exp(lp)
    p[np.arange(len(y)), y] -= 1
    p /= len(y)
    gW, gb = X.T @ p + lam * W, p.sum(0)
    mean = X.mean(0)
    scale = np.sqrt(np.mean((X - mean) ** 2, axis=0) + lam)
    raw_inf = float(max(abs(gW).max(), abs(gb).max()))
    coordinate_inf = float(max(abs((gW - mean[:, None] * gb) / scale[:, None]).max(), abs(gb).max()))
    return value, raw_inf, coordinate_inf, score


reports = {n: json.loads(read({'path': str(ROOT / n), 'sha256': s})) for n, s in PINS.items()}
plan, fit, seal, test = [reports[n] for n in ('PLAN.json', 'FIT_RESULT.json', 'SELECTION_SEAL.json', 'TEST_RESULT.json')]
assert fit['passed'] and test['passed'] and fit['test_arrays_read'] == seal['test_arrays_read_before_seal'] == 0
assert test['selection_seal_sha256'] == PINS['SELECTION_SEAL.json']
for name, digest in plan['executed_sources'].items():
    read({'path': str(ROOT / name), 'sha256': digest})
old_fit = json.loads(read(plan['v1_inputs']['fit_result']))
old_rows = {r['key']: r for r in old_fit['rows']}
old_test = json.loads(read(plan['v1_inputs']['test_result']))
old_test_rows = {(r['key'], r['method']): r for r in old_test['rows']}
fit_inputs = json.loads(read(seal['fit_inputs']))
test_inputs = json.loads(read(seal['test_inputs']))
fit_desc = {r['key']: r for r in fit_inputs['rows']}
test_desc = {r['key']: r for r in test_inputs['rows']}
validation_y, test_y = array(fit_inputs['validation_labels']), array(test_inputs['test_labels'])
selections = {(r['key'], r['role']): r for r in seal['selected']}
test_rows = {(r['key'], r['role']): r for r in test['rows']}
status_counts = collections.Counter()
message_counts = collections.Counter()
objective_reductions = []
terminal_gradients = []
largest_total_iterations = 0

for row in fit['rows']:
    key = row['key']
    X, y = array(fit_desc[key]['fit_features']), array(fit_desc[key]['fit_labels'])
    validation_X, test_X = array(fit_desc[key]['validation_features']), array(test_desc[key]['test_features'])
    current = np.load(io.BytesIO(read(row['candidate_arrays'])), allow_pickle=False)
    old = np.load(io.BytesIO(read(row['v1_candidate_arrays'])), allow_pickle=False)
    assert row['v1_candidate_arrays'] == old_rows[key]['candidate_arrays']
    for candidate in row['candidates']:
        cid, lam, diag = candidate['id'], candidate['parameter'], candidate['diagnostic']
        W, b = current[cid + '_W'], current[cid + '_b']
        trace = current[cid + '_iteration_trace']
        value, raw_inf, coordinate_inf, train_score = objective_gradient(X, y, W, b, lam)
        old_value, old_raw_inf, old_coordinate_inf, _ = objective_gradient(X, y, old[cid + '_W'], old[cid + '_b'], lam)
        old_candidate = next(c for c in old_rows[key]['candidates'] if c['id'] == cid)
        assert lam == old_candidate['parameter']
        MAX['objective'] = max(MAX['objective'], norm_error(value, candidate['final_objective']),
                               norm_error(old_value, candidate['v1_objective']))
        terminal = diag['adopted_terminal_equivalence']
        MAX['raw_gradient'] = max(MAX['raw_gradient'], norm_error(raw_inf, terminal['raw_gradient_inf']))
        MAX['coordinate_gradient'] = max(MAX['coordinate_gradient'], norm_error(coordinate_inf, terminal['coordinate_gradient_inf']))
        assert MAX['objective'] <= 1e-10 and MAX['raw_gradient'] <= 1e-9 and MAX['coordinate_gradient'] <= 1e-9
        assert value <= old_value + diag['adoption_objective_tolerance']
        assert norm_error(old_value - value, candidate['objective_reduction']) <= 1e-10
        objective_reductions.append(old_value - value)
        terminal_gradients.append({'raw': raw_inf, 'coordinate': coordinate_inf})
        assert candidate['continued_parameters_adopted'] and diag['solver_status'] == 0 and diag['terminal_qualification_error'] is None
        niter, prior_niter = diag['additional_iterations'], diag['v1_iterations']
        assert trace.shape == (niter + 1, 7) and np.isfinite(trace).all()
        assert np.array_equal(trace[:, 0], np.arange(niter + 1))
        assert np.array_equal(trace[:, 1], prior_niter + np.arange(niter + 1))
        assert diag['total_iterations'] == prior_niter + niter <= 2000
        assert np.all(np.diff(trace[:, 5]) >= 0) and np.all(np.diff(trace[:, 6]) >= 0)
        assert trace[-1, 5] == diag['objective_closure_calls']
        assert diag['recorded_accepted_iterations'] == niter
        MAX['trace_objective'] = max(MAX['trace_objective'], norm_error(trace[0, 2], old_value), norm_error(trace[-1, 2], value))
        MAX['trace_gradient'] = max(MAX['trace_gradient'], norm_error(trace[0, 3], old_coordinate_inf),
                                   norm_error(trace[0, 4], old_raw_inf), norm_error(trace[-1, 3], coordinate_inf),
                                   norm_error(trace[-1, 4], raw_inf))
        if niter:
            MAX['trace_objective_increase'] = max(MAX['trace_objective_increase'], float(np.diff(trace[:, 2]).max()))
        assert MAX['trace_objective'] <= 1e-10 and MAX['trace_gradient'] <= 1e-9 and MAX['trace_objective_increase'] <= 1e-10
        metric(train_score, y, candidate['training'])
        metric(np.einsum('nd,dk->nk', validation_X, W) + b, validation_y, candidate['validation'])
        COUNTS['candidates'] += 1
        COUNTS['train_metrics'] += 1
        COUNTS['validation_metrics'] += 1
        COUNTS['trace_accepted_iterations'] += niter
        largest_total_iterations = max(largest_total_iterations, diag['total_iterations'])
        status_counts[str(diag['solver_status'])] += 1
        message_counts[diag['solver_message']] += 1
    primary = old_rows[key]['selected']['ce']
    secondary = min(row['candidates'], key=lambda c: (-c['validation']['correct'], -c['validation']['macro_f1'],
                                                    c['weight_frobenius_norm'], c['menu_index']))['id']
    assert primary == selections[key, 'primary']['candidate_id'] == row['primary_fixed_v1_selection']
    assert secondary == selections[key, 'secondary']['candidate_id'] == row['secondary_validation_selection']
    prior_scores = np.load(io.BytesIO(read(old_test_rows[key, 'ce']['score_arrays'])), allow_pickle=False)
    prior_prediction = prior_scores['ce_predictions']
    computed = {}
    for role, cid in (('primary', primary), ('secondary', secondary)):
        result = test_rows[key, role]
        assert result['candidate_id'] == cid
        scores = np.load(io.BytesIO(read(result['score_arrays'])), allow_pickle=False)
        if cid not in computed:
            actual = np.einsum('nd,dk->nk', test_X, current[cid + '_W']) + current[cid + '_b']
            MAX['test_score'] = max(MAX['test_score'], norm_error(actual, scores[cid + '_scores']))
            assert MAX['test_score'] <= 1e-10
            computed[cid] = actual
            COUNTS['unique_test_heads'] += 1
        predicted = metric(computed[cid], test_y, result['test'])
        mismatches = int((predicted != scores[cid + '_predictions']).sum())
        COUNTS['test_class_mismatches'] += mismatches
        assert mismatches == 0
        old_correct, new_correct = prior_prediction == test_y, predicted == test_y
        pair = {'both_correct': int((old_correct & new_correct).sum()),
                'new_only_correct': int((~old_correct & new_correct).sum()),
                'old_only_correct': int((old_correct & ~new_correct).sum()),
                'both_wrong': int((~old_correct & ~new_correct).sum()),
                'prediction_disagreements': int((prior_prediction != predicted).sum())}
        assert pair == result['paired_vs_v1_ce']
        if role == 'primary':
            assert result['fixed_v1_lambda'] and cid == old_test_rows[key, 'ce']['candidate_id']
            COUNTS['primary_changed_test_predictions'] += pair['prediction_disagreements']
            COUNTS['primary_new_only_correct'] += pair['new_only_correct']
            COUNTS['primary_old_only_correct'] += pair['old_only_correct']
        COUNTS['canonical_test_role_rows'] += 1
        scores.close()
    current.close()
    old.close()
    prior_scores.close()

for alias in seal['aliases']:
    for role in ('primary', 'secondary'):
        a, b = test_rows[alias['key'], role], test_rows[alias['alias_of'], role]
        assert a['test'] == b['test'] and a['score_arrays'] == b['score_arrays']
assert COUNTS['candidates'] == COUNTS['train_metrics'] == COUNTS['validation_metrics'] == 207
assert COUNTS['trace_accepted_iterations'] == fit['counts']['additional_optimizer_iterations'] == 40719
assert COUNTS['unique_test_heads'] == test['distinct_selected_heads_evaluated'] == 71
assert COUNTS['canonical_test_role_rows'] == 138
result = {'schema': 'frozen_readout_convergence_independent_arithmetic_audit_v2', 'passed': True,
    'source_sha256': globals().get('EXECUTED_SOURCE_SHA256'), 'input_report_pins': PINS,
    'counts': COUNTS, 'maximum_normalized_errors': MAX, 'solver_status_counts': dict(status_counts),
    'solver_message_counts': dict(message_counts), 'maximum_total_iterations': largest_total_iterations,
    'objective_reduction_min': min(objective_reductions), 'objective_reduction_max': max(objective_reductions),
    'maximum_raw_gradient_inf': max(r['raw'] for r in terminal_gradients),
    'maximum_coordinate_gradient_inf': max(r['coordinate'] for r in terminal_gradients),
    'files_verified': len(FILES), 'physical_arrays_verified': len(CACHE), 'file_manifest': FILES,
    'wall_seconds': time.perf_counter() - START, 'no_new_fits': True, 'optimizer_steps': 0,
    'encoder_calls': 0, 'global_optimum_gap_claimed': False,
    'scope': 'Saved floating arithmetic and endpoint trace audit; intermediate parameters were not archived, no formal global-gap or fresh-blind claim'}
raw = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
print(json.dumps({'bytes': len(raw), 'sha256': sha(raw), 'gzip_base64': base64.b64encode(gzip.compress(raw, mtime=0)).decode()}), flush=True)
