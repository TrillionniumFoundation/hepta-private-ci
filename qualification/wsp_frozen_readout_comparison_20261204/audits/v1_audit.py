"""Independent, read-only arithmetic audit; no model fitting or reselection.

Uses a separate confusion/softmax implementation and einsum affine evaluation.
Checks normal equations and LDA linear systems directly rather than reusing the
fitter's SVD/eigendecomposition. Historical test is only audited after its seal.
"""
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
import numpy as np
from scipy.special import logsumexp

START = time.perf_counter()
ROOT = Path('/home/qian-qi/wsp-public-20261204/frozen_readout_comparison_v1')
PINS = {'PLAN.json': '26967eb911a23846d0b5a7cdfbc4e900704cc93a4f84665f0cc5423f3ea5346d',
        'FIT_RESULT.json': '729b53e540cfd0afa6429fa296ea5f53dc2bd5ae5bd4fa7e3d058c3bc076b6cb',
        'SELECTION_SEAL.json': '945a88c397dea983c15c3581f2a0520431b38e9fb188e4719ad81571812ad116',
        'TEST_RESULT.json': '82d235ee3f62f4136d80cbe821c83e527557cb466a55ae4557b968b1de5473d9'}
CACHE = {}
FILES = {}
MAX = {k: 0.0 for k in ('metric', 'saved_test_score', 'ridge_normal', 'ridge_bias', 'lda_system',
                       'lda_bias', 'ce_objective', 'ce_raw_gradient', 'ce_coordinate_gradient')}
COUNT = {'train_candidate_metrics': 0, 'validation_candidate_metrics': 0, 'test_head_metrics': 0,
         'ridge_equations': 0, 'lda_equations': 0, 'ce_objective_gradient': 0, 'class_mismatches': 0}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(pin):
    path = pin['path']
    raw = Path(path).read_bytes()
    assert sha(raw) == pin['sha256']
    if 'bytes' in pin:
        assert len(raw) == pin['bytes']
    FILES[path] = {'bytes': len(raw), 'sha256': sha(raw)}
    return raw


def array(desc):
    identity = desc['path'], desc['sha256']
    if identity not in CACHE:
        value = np.load(io.BytesIO(read(desc)), allow_pickle=False)
        payload = desc['payload']
        assert value.shape == tuple(payload['shape']) and value.dtype.str == payload['dtype_str']
        assert value.nbytes == payload['bytes'] and sha(value.tobytes(order='C')) == payload['sha256']
        assert np.isfinite(value).all()
        CACHE[identity] = value
    return CACHE[identity]


def error(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float(np.max(np.abs(a - b)) / max(1.0, float(np.max(np.abs(a))), float(np.max(np.abs(b)))))


def verify_metric(score, labels, recorded):
    predicted = np.argmax(score, axis=1)
    confusion = np.zeros((12, 12), dtype=np.int64)
    np.add.at(confusion, (labels, predicted), 1)
    assert confusion.tolist() == recorded['confusion']
    assert int(np.trace(confusion)) == recorded['correct']
    denom = confusion.sum(axis=0) + confusion.sum(axis=1)
    f1 = [2.0 * confusion[k, k] / denom[k] if denom[k] else 0.0 for k in range(12)]
    log_probability = score - logsumexp(score, axis=1)[:, None]
    probability = np.exp(log_probability)
    brier = ((probability * probability).sum(axis=1) - 2 * probability[np.arange(len(labels)), labels] + 1).mean()
    actual = {'accuracy': float(np.trace(confusion) / len(labels)), 'macro_f1': float(np.mean(f1)),
              'nll': float(-log_probability[np.arange(len(labels)), labels].mean()), 'brier': float(brier)}
    for key, value in actual.items():
        difference = error(value, recorded[key])
        MAX['metric'] = max(MAX['metric'], difference)
        assert difference <= 1e-10, (key, difference)
    assert error(f1, recorded['class_f1']) <= 1e-12
    return predicted


reports = {name: json.loads(read({'path': str(ROOT / name), 'sha256': digest})) for name, digest in PINS.items()}
plan, fit, seal, test = [reports[name] for name in ('PLAN.json', 'FIT_RESULT.json', 'SELECTION_SEAL.json', 'TEST_RESULT.json')]
assert fit['passed'] and test['passed'] and fit['test_arrays_read'] == seal['test_arrays_read_before_seal'] == 0
assert test['selection_seal_sha256'] == PINS['SELECTION_SEAL.json']
for name, digest in plan['executed_sources'].items():
    read({'path': str(ROOT / name), 'sha256': digest})
fit_inputs = json.loads(read(seal['fit_inputs']))
test_inputs = json.loads(read(seal['test_inputs']))
fit_desc = {r['key']: r for r in fit_inputs['rows']}
test_desc = {r['key']: r for r in test_inputs['rows']}
validation_labels = array(fit_inputs['validation_labels'])
test_labels = array(test_inputs['test_labels'])
test_rows = {(r['key'], r['method']): r for r in test['rows']}
selected = {(r['key'], r['method']): r for r in seal['selected']}
ce_stops = {}

for row in fit['rows']:
    X, y = array(fit_desc[row['key']]['fit_features']), array(fit_desc[row['key']]['fit_labels'])
    validation_X = array(fit_desc[row['key']]['validation_features'])
    test_X = array(test_desc[row['key']]['test_features'])
    mean = X.mean(axis=0)
    centered = X - mean
    Y = np.zeros((len(y), 12))
    Y[np.arange(len(y)), y] = 1
    counts = np.bincount(y, minlength=12)
    means = np.array([X[y == k].sum(axis=0) / counts[k] for k in range(12)])
    covariance = sum((X[y == k] - means[k]).T @ (X[y == k] - means[k]) for k in range(12)) / len(y)
    archive = np.load(io.BytesIO(read(row['candidate_arrays'])), allow_pickle=False)
    for candidate in row['candidates']:
        identity, method, parameter = candidate['id'], candidate['method'], candidate['parameter']
        W, b = archive[identity + '_W'], archive[identity + '_b']
        assert np.isfinite(W).all() and np.isfinite(b).all()
        assert error(np.sqrt((W * W).sum()), candidate['weight_frobenius_norm']) <= 1e-12
        train_score = np.einsum('nd,dk->nk', X, W) + b
        verify_metric(train_score, y, candidate['training'])
        COUNT['train_candidate_metrics'] += 1
        verify_metric(np.einsum('nd,dk->nk', validation_X, W) + b, validation_labels, candidate['validation'])
        COUNT['validation_candidate_metrics'] += 1
        if method == 'ridge':
            rhs = centered.T @ (Y - Y.mean(0))
            lhs = (centered.T @ centered + len(y) * parameter * np.eye(X.shape[1])) @ W
            residual = error(lhs, rhs)
            bias_error = error(b, Y.mean(0) - mean @ W)
            MAX['ridge_normal'], MAX['ridge_bias'] = max(MAX['ridge_normal'], residual), max(MAX['ridge_bias'], bias_error)
            assert residual <= 1e-10 and bias_error <= 1e-10
            COUNT['ridge_equations'] += 1
        elif method == 'lda':
            sigma = (1 - parameter) * covariance + parameter * np.trace(covariance) / X.shape[1] * np.eye(X.shape[1])
            residual = error(sigma @ W, means.T)
            expected_b = np.log(counts / len(y)) - 0.5 * np.einsum('kd,dk->k', means, W)
            bias_error = error(b, expected_b)
            MAX['lda_system'], MAX['lda_bias'] = max(MAX['lda_system'], residual), max(MAX['lda_bias'], bias_error)
            assert residual <= 1e-8 and bias_error <= 1e-8
            COUNT['lda_equations'] += 1
        else:
            log_probability = train_score - logsumexp(train_score, axis=1)[:, None]
            objective = float(-log_probability[np.arange(len(y)), y].mean() + parameter * (W * W).sum() / 2)
            diff = (np.exp(log_probability) - Y) / len(y)
            raw_gW, raw_gb = X.T @ diff + parameter * W, diff.sum(0)
            raw_inf = max(abs(raw_gW).max(), abs(raw_gb).max())
            scale = np.sqrt((centered * centered).mean(0) + parameter)
            coord_inf = max(abs((raw_gW - mean[:, None] * raw_gb) / scale[:, None]).max(), abs(raw_gb).max())
            diag = candidate['diagnostic']
            MAX['ce_objective'] = max(MAX['ce_objective'], error(objective, diag['objective']))
            MAX['ce_raw_gradient'] = max(MAX['ce_raw_gradient'], error(raw_inf, diag['terminal_equivalence']['raw_gradient_inf']))
            MAX['ce_coordinate_gradient'] = max(MAX['ce_coordinate_gradient'], error(coord_inf, diag['terminal_equivalence']['coordinate_gradient_inf']))
            assert max(MAX[k] for k in ('ce_objective', 'ce_raw_gradient', 'ce_coordinate_gradient')) <= 1e-8
            assert diag['iterations'] <= 200 and diag['solver_status'] in (0, 1)
            ce_stops[str(diag['solver_status'])] = ce_stops.get(str(diag['solver_status']), 0) + 1
            COUNT['ce_objective_gradient'] += 1
    for method in ('ridge', 'lda', 'ce'):
        eligible = [c for c in row['candidates'] if c['method'] == method and c['eligible']]
        winner = min(eligible, key=lambda c: (-c['validation']['correct'], -c['validation']['macro_f1'],
                                            c['weight_frobenius_norm'], c['menu_index']))
        assert winner['id'] == row['selected'][method] == selected[row['key'], method]['candidate_id']
        result = test_rows[row['key'], method]
        assert result['candidate_id'] == winner['id']
        W, b = archive[winner['id'] + '_W'], archive[winner['id'] + '_b']
        reconstructed = np.einsum('nd,dk->nk', test_X, W) + b
        score_archive = np.load(io.BytesIO(read(result['score_arrays'])), allow_pickle=False)
        recorded_score = score_archive[method + '_scores']
        difference = error(reconstructed, recorded_score)
        MAX['saved_test_score'] = max(MAX['saved_test_score'], difference)
        assert difference <= 1e-10
        prediction = verify_metric(reconstructed, test_labels, result['test'])
        mismatches = int(np.count_nonzero(prediction != score_archive[method + '_predictions']))
        COUNT['class_mismatches'] += mismatches
        assert mismatches == 0
        COUNT['test_head_metrics'] += 1
        score_archive.close()
    archive.close()

for alias in fit_inputs['aliases']:
    for method in ('ridge', 'lda', 'ce'):
        a, b = test_rows[alias['key'], method], test_rows[alias['alias_of'], method]
        assert a['alias_of'] == alias['alias_of'] and a['test'] == b['test'] and a['score_arrays'] == b['score_arrays']
assert COUNT['train_candidate_metrics'] == COUNT['validation_candidate_metrics'] == 621
assert COUNT['ridge_equations'] == COUNT['lda_equations'] == COUNT['ce_objective_gradient'] == COUNT['test_head_metrics'] == 207
result = {'schema': 'frozen_readout_independent_arithmetic_audit_v1', 'passed': True,
    'source_sha256': globals().get('EXECUTED_SOURCE_SHA256'), 'input_report_pins': PINS, 'counts': COUNT,
    'maximum_normalized_errors': MAX, 'ce_status_counts': ce_stops,
    'physical_arrays_verified': len(CACHE), 'files_verified': len(FILES), 'file_manifest': FILES,
    'no_new_fits': True, 'encoder_calls': 0, 'optimizer_steps': 0, 'gradient_evaluations_for_audit_only': 207,
    'wall_seconds': time.perf_counter() - START,
    'scope': 'Independent saved-data arithmetic audit; floating tolerances, no formal outward bound or fresh blind claim'}
raw = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
print(json.dumps({'bytes': len(raw), 'sha256': sha(raw), 'gzip_base64': base64.b64encode(gzip.compress(raw, mtime=0)).decode()}), flush=True)
