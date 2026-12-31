"""Read-only independent recalculation of already sealed research outcomes."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.optimize import nnls

started = time.monotonic()
root = Path('/home/qian-qi/work/hepta-readout-objective-ed6d/repo/research/readout_objective_alignment_20261231')
out = Path('/home/qian-qi/work/hepta-readout-rootcheck-ed6d')
out.mkdir(exist_ok=True)
primary = 'margin_projected_protected'
paths = [root/'PROTOCOL.json', root/'confirmation_001/RESULT.json', root/'confirmation_001/initializer.f64le']
paths += [root/'confirmation_001'/f'{name}.csv' for name in ['fit', 'development', 'official_test']]
paths += [root/'run_001'/name/'WEIGHTS.npz' for name in ['prior', primary, 'softmax_ce']]
paths += [root/'run_001'/primary/'CANDIDATE.f64le', root/'confirmation_001/official_test_predictions.csv']

def hashes():
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

before = hashes()
protocol = json.loads((root/'PROTOCOL.json').read_text())
reference = json.loads((root/'confirmation_001/RESULT.json').read_text())
assert before[str(root/'PROTOCOL.json')] == '3dbf84851d8437f6a6cdcfbd39bbd55c2ad0824154e4f240c761b7fed777a4f8'
assert before[str(root/'confirmation_001/RESULT.json')] == '0f85bc74698fe70d21f1f927eb526a92496466ce47fbcdae863f2de2882f695c'
prior = np.load(root/'run_001/prior/WEIGHTS.npz', allow_pickle=False)['weights']
weight = np.load(root/'run_001'/primary/'WEIGHTS.npz', allow_pickle=False)['weights']
initializer = np.fromfile(root/'confirmation_001/initializer.f64le', dtype='<f8')
candidate_bytes = (root/'run_001'/primary/'CANDIDATE.f64le').read_bytes()
assert hashlib.sha256(candidate_bytes).hexdigest() == '6a7e4caa00bb7445f42b061ad976107f414d2271a1c8f0ee455de2c41fe28d96'
assert candidate_bytes[:608] == (root/'confirmation_001/initializer.f64le').read_bytes()[:608]
assert np.array_equal(prior, initializer[76:].reshape(9, 10))
assert np.array_equal(weight, np.frombuffer(candidate_bytes, dtype='<f8')[76:].reshape(9, 10))

def data(name):
    rows = np.genfromtxt(root/'confirmation_001'/f'{name}.csv', delimiter=',', names=True)
    x = np.column_stack([rows[f'f{i}'] for i in range(8)] + [np.ones(len(rows))])
    labels = rows['label'].astype(np.int64)
    assert np.array_equal(labels, rows['label']) and np.isfinite(x).all()
    assert np.all((labels >= 0) & (labels < 10))
    original_logits = np.column_stack([rows[f'l{i}'] for i in range(10)])
    error = float(np.max(np.abs(x@prior-original_logits)))
    assert error <= 5e-12
    return rows, x, labels, error

fit, x, y, fit_error = data('fit')
assert len(fit) == 256
assert np.array_equal(fit['sample'], [(37*i+17)%1000 for i in range(256)])
z0 = x@prior
target = z0.copy()
for i, label in enumerate(y):
    others = sorted((k for k in range(10) if k != label), key=lambda k: (-z0[i,k], k))
    total, count, threshold = float(z0[i,label]), 1, float(z0[i,label])
    for k in others:
        if z0[i,k]+1 <= threshold:
            break
        total += float(z0[i,k]+1)
        count += 1
        threshold = total/count
    target[i,label] = threshold
    for k in others:
        target[i,k] = min(z0[i,k], threshold-1)
assert min(target[i,label]-target[i,k] for i,label in enumerate(y) for k in range(10) if k != label) >= 1-1e-12
delta = weight-prior
gradient = x.T@(x@weight-target)+delta
protected = np.flatnonzero(np.argmax(z0[:128],axis=1) == y[:128])
assert len(protected) == 92
a, b, old_margins, actual_margins = [], [], [], []
for i in protected:
    for k in range(10):
        if k == y[i]:
            continue
        selector = np.zeros(10)
        selector[y[i]], selector[k] = 1, -1
        margin = float(z0[i,y[i]]-z0[i,k])
        a.append(np.outer(x[i],selector).ravel())
        b.append(-0.5*margin)
        old_margins.append(margin)
        actual_margins.append(float((x[i]@weight)[y[i]]-(x[i]@weight)[k]))
a, b = np.array(a), np.array(b)
slack = a@delta.ravel()-b
active = np.flatnonzero(slack <= 1e-7)
mu = np.zeros(len(slack))
mu[active], _ = nnls(a[active].T, gradient.ravel(), maxiter=10000)
stationarity = gradient.ravel()-a.T@mu
scale = max(1.0, float(np.max(np.abs(gradient))), float(np.max(np.abs(a.T@mu))))
checks = {
    'primal_max_violation': float(max(0, -np.min(slack))),
    'dual_minimum': float(np.min(mu)),
    'stationarity_infinity': float(np.max(np.abs(stationarity))),
    'stationarity_scale': scale,
    'stationarity_scaled': float(np.max(np.abs(stationarity))/scale),
    'complementarity_infinity': float(np.max(np.abs(mu*slack))),
    'minimum_actual_protected_margin': min(actual_margins),
    'all_protected_argmax_retained': bool(np.array_equal(np.argmax(x[protected]@weight,axis=1),y[protected])),
    'protected_feature_rank': int(np.linalg.matrix_rank(x[protected])),
    'protected_rows': len(protected), 'constraints': len(slack), 'active_for_dual_verification': len(active),
}
assert checks['primal_max_violation'] <= 1e-7
assert checks['stationarity_scaled'] <= 1e-6 and checks['complementarity_infinity'] <= 1e-6
assert checks['minimum_actual_protected_margin'] > 1e-7 and checks['all_protected_argmax_retained']
objective = float((np.sum((x@weight-target)**2)+np.sum(delta**2))/2)
assert abs(objective-98.01138419894723) <= 1e-8

def metrics(features, labels, weights, baseline):
    z = features@weights
    shifted = z-z.max(axis=1,keepdims=True)
    logsum = np.log(np.exp(shifted).sum(axis=1))
    predictions = z.argmax(axis=1)
    right = predictions == labels
    old_right = (features@baseline).argmax(axis=1) == labels
    return {
        'correct': int(right.sum()),
        'mean_ce': float(np.mean(logsum-shifted[np.arange(len(labels)),labels])),
        'prior_wrong_candidate_right': int(np.sum(~old_right & right)),
        'prior_right_candidate_wrong': int(np.sum(old_right & ~right)),
    }, predictions

paired = {}
for name, expected_rows in [('development',1495), ('official_test',3498)]:
    rows, features, labels, feature_error = data(name)
    assert len(rows) == expected_rows
    paired[name] = {'native_prior_logit_error':feature_error}
    for arm, weights in [('prior',prior),(primary,weight)]:
        m, predictions = metrics(features,labels,weights,prior)
        expected = reference['results'][name][arm]
        for key in ['correct','prior_wrong_candidate_right','prior_right_candidate_wrong']:
            assert m[key] == expected[key]
        assert abs(m['mean_ce']-expected['mean_ce']) <= 5e-12
        paired[name][arm] = m
        if name == 'official_test':
            original_predictions = np.genfromtxt(root/'confirmation_001/official_test_predictions.csv',delimiter=',',names=True)
            assert np.array_equal(original_predictions['sample'], np.arange(3498))
            assert np.array_equal(original_predictions['label'], labels)
            assert np.array_equal(original_predictions[arm],predictions)

ce_weight = np.load(root/'run_001/softmax_ce/WEIGHTS.npz',allow_pickle=False)['weights']
z = x@ce_weight
p = np.exp(z-z.max(axis=1,keepdims=True))
p /= p.sum(axis=1,keepdims=True)
p[np.arange(len(y)),y] -= 1
ce_gradient = x.T@p+(ce_weight-prior)
ce_gap_bound = float(np.sum(ce_gradient**2)/2)
assert not reference['results']['official_test']['softmax_ce']['numerically_eligible']
after = hashes()
assert before == after
result = {
    'schema':'independent-fixed-readout-recalculation-v1',
    'scope':'Recalculation of sealed weights and existing features only; not a second confirmation cohort.',
    'primary':primary,
    'source_inputs_unchanged':True,
    'input_hashes':before,
    'projection_and_protection':checks,
    'primary_objective':objective,
    'primary_edit_frobenius':float(np.linalg.norm(delta)),
    'independent_dual_scope':'NNLS reconstructs nonnegative multipliers for the fixed primal only; not original SLSQP multipliers and no candidate optimization.',
    'paired_recalculation':paired,
    'ce_diagnostic':{
        'gradient_l2':float(np.linalg.norm(ce_gradient)),
        'lambda_one_strong_convexity_gap_bound_from_numeric_gradient':ce_gap_bound,
        'original_numerical_eligibility_changed':False,
        'scope':'Posthoc numeric objective diagnostic; not an exact interval proof and not a new acceptance gate.',
    },
    'candidate_fit_calls':0,
    'new_body_forward_calls':0,
    'wall_seconds':time.monotonic()-started,
}
destination = out/'RESULT.json'
assert not destination.exists(), 'reuse the original durable verification job'
destination.write_text(json.dumps(result,indent=2)+'\n')
np.savez(out/'DUAL_VERIFICATION.npz',active_indices=active,multipliers=mu,stationarity=stationarity,slack=slack)
print(json.dumps(result,indent=2))
