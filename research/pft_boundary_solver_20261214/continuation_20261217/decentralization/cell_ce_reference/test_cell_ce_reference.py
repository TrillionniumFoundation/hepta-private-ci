"""Bounded synthetic checks for normalization, vocabulary, HVP and spectrum risks."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import unittest

import numpy as np
from cell_ce_reference import Cell, CellObjective

OBSERVATIONS = {}
SEED = 20261218


def fixture():
    rng = np.random.default_rng(SEED)
    n, m, d, vocabulary = 11, 8, 4, 7
    hidden = rng.normal(size=(n, d))
    protected = rng.normal(size=(m, d))
    logits = rng.normal(size=(n, vocabulary))
    labels = np.array([0, 1, 6, 2, 5, 4, 1, 0, 6, 3, 5], dtype=np.int64)
    classes = np.array([5, 1, 6], dtype=np.int64)  # Intentionally not sorted.
    delta = 0.2 * rng.normal(size=(d, len(classes)))
    direction = 0.3 * rng.normal(size=delta.shape)
    train_ranges = ((0, 1), (1, 8), (8, 11), (0, 0), (0, 0))
    protected_ranges = ((0, 5), (5, 5), (5, 7), (7, 8), (0, 0))
    cells = [Cell(hidden[a:b], logits[a:b], labels[a:b], protected[s:t], classes)
             for (a, b), (s, t) in zip(train_ranges, protected_ranges)]
    return dict(hidden=hidden, protected=protected, logits=logits, labels=labels,
                classes=classes, delta=delta, direction=direction,
                cells=cells, beta=0.7, ridge=0.3)


def central_full_vocabulary(data, delta, direction=None):
    """Independent concatenated oracle: explicitly materializes ALL class logits.

    This does not use Cell.sums, its compressed outside mass, or its aggregator.
    """
    h, p, classes = data['hidden'], data['protected'], data['classes']
    logits = data['logits'].copy()
    logits[:, classes] += h @ delta
    peak = logits.max(axis=1, keepdims=True)
    exp = np.exp(logits - peak)
    probabilities = exp / exp.sum(axis=1, keepdims=True)
    n = len(h)
    target_logits = logits[np.arange(n), data['labels']]
    nll = peak[:, 0] + np.log(exp.sum(axis=1)) - target_logits
    residual = probabilities.copy()
    residual[np.arange(n), data['labels']] -= 1.0
    protect = p @ delta
    value = (float(nll.mean()) + data['beta'] * float(np.sum(protect**2)) / (2 * len(p))
             + data['ridge'] * float(np.sum(delta**2)) / 2)
    gradient = (h.T @ residual[:, classes] / n
                + data['beta'] * p.T @ protect / len(p) + data['ridge'] * delta)
    hvp = None
    if direction is not None:
        all_direction_logits = np.zeros_like(logits)
        all_direction_logits[:, classes] = h @ direction
        product = probabilities * (all_direction_logits
                    - np.sum(probabilities * all_direction_logits, axis=1, keepdims=True))
        hvp = (h.T @ product[:, classes] / n
               + data['beta'] * p.T @ (p @ direction) / len(p) + data['ridge'] * direction)
    return value, gradient, hvp


def max_abs(value):
    return float(np.max(np.abs(value)))


class CellCERisks(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.obj = CellObjective(self.data['cells'], self.data['beta'], self.data['ridge'])

    def test_unequal_and_empty_shards_match_concatenated_full_vocabulary(self):
        d = self.data
        got = self.obj.evaluate(d['delta'], d['direction'])
        value, grad, hvp = central_full_vocabulary(d, d['delta'], d['direction'])
        self.assertEqual([x.training_rows for x in got.local], [1, 7, 3, 0, 0])
        self.assertEqual([x.protection_rows for x in got.local], [5, 0, 2, 1, 0])
        self.assertEqual((got.training_rows, got.protection_rows), (11, 8))
        np.testing.assert_allclose(got.value, value, rtol=0, atol=2e-12)
        np.testing.assert_allclose(got.gradient, grad, rtol=0, atol=2e-12)
        np.testing.assert_allclose(got.hvp, hvp, rtol=0, atol=2e-12)
        empty = got.local[-1]
        self.assertEqual((empty.ce_value_sum, empty.protection_half_squared_sum), (0.0, 0.0))
        np.testing.assert_array_equal(empty.ce_gradient_sum, np.zeros_like(d['delta']))
        np.testing.assert_array_equal(empty.ce_hvp_sum, np.zeros_like(d['delta']))
        OBSERVATIONS['central_equivalence'] = dict(value_abs_error=abs(got.value-value),
            gradient_max_abs_error=max_abs(got.gradient-grad), hvp_max_abs_error=max_abs(got.hvp-hvp),
            training_shards=[1,7,3,0,0], protection_shards=[5,0,2,1,0],
            labels_outside_C=int(np.sum(~np.isin(d['labels'], d['classes']))))

    def test_outside_target_and_full_vocabulary_denominator_analytic_case(self):
        h = np.array([[1.0, -2.0]])
        cell = Cell(h, np.array([[0.0, 0.0, 10.0]]), np.array([2]),
                    np.zeros((1, 2)), np.array([0, 1]))
        local = cell.sums(np.zeros((2, 2)))
        q = np.exp(-10.0) / (1 + 2*np.exp(-10.0))
        expected_loss = np.log1p(2*np.exp(-10.0))
        expected_gradient = h.T @ np.array([[q, q]])
        np.testing.assert_allclose(local.ce_value_sum, expected_loss, rtol=0, atol=2e-15)
        np.testing.assert_allclose(local.ce_gradient_sum, expected_gradient, rtol=0, atol=2e-15)
        OBSERVATIONS['outside_target'] = dict(observed_loss=local.ce_value_sum,
            analytic_loss=float(expected_loss), selected_probability_each=float(q))

    def test_all_classes_writable_and_common_logit_shift_null_mode(self):
        d = self.data
        classes = np.arange(d['logits'].shape[1], dtype=np.int64)
        cell = Cell(d['hidden'], d['logits'], d['labels'], d['protected'], classes)
        rng = np.random.default_rng(SEED + 1)
        delta = 0.1*rng.normal(size=(cell.d, cell.c))
        direction = np.repeat(rng.normal(size=(cell.d, 1)), cell.c, axis=1)
        before = cell.sums(delta, direction)
        after = cell.sums(delta+direction)
        np.testing.assert_allclose(before.ce_value_sum, after.ce_value_sum, rtol=0, atol=2e-12)
        np.testing.assert_allclose(before.ce_hvp_sum, np.zeros_like(delta), rtol=0, atol=2e-12)
        OBSERVATIONS['all_classes'] = dict(common_shift_loss_abs_change=abs(before.ce_value_sum-after.ce_value_sum),
                                          common_shift_ce_hvp_max_abs=max_abs(before.ce_hvp_sum))

    def test_gradient_matches_independent_value_finite_differences(self):
        d = self.data
        step = 1e-5
        numerical = np.empty_like(d['delta'])
        for i in range(self.obj.d):
            for j in range(self.obj.c):
                offset = np.zeros_like(d['delta']); offset[i,j] = step
                plus = central_full_vocabulary(d, d['delta']+offset)[0]
                minus = central_full_vocabulary(d, d['delta']-offset)[0]
                numerical[i,j] = (plus-minus)/(2*step)
        got = self.obj.evaluate(d['delta']).gradient
        np.testing.assert_allclose(got, numerical, rtol=3e-8, atol=3e-10)
        OBSERVATIONS['gradient_finite_difference'] = dict(step=step,max_abs_error=max_abs(got-numerical),
                                                          atol=3e-10,rtol=3e-8)

    def test_hvp_matches_independent_gradient_finite_differences(self):
        d = self.data
        step = 1e-5
        plus = central_full_vocabulary(d, d['delta'] + step*d['direction'])[1]
        minus = central_full_vocabulary(d, d['delta'] - step*d['direction'])[1]
        numerical = (plus-minus)/(2*step)
        got = self.obj.evaluate(d['delta'], d['direction']).hvp
        np.testing.assert_allclose(got, numerical, rtol=3e-8, atol=3e-10)
        OBSERVATIONS['hvp_finite_difference'] = dict(step=step,max_abs_error=max_abs(got-numerical),
                                                   atol=3e-10,rtol=3e-8)

    def test_Q_whitened_full_dc_hessian_spectral_bound(self):
        d, obj = self.data, self.obj
        count = obj.d*obj.c
        hessian = np.empty((count,count))
        for column in range(count):
            basis = np.eye(count)[:,column].reshape((obj.d,obj.c),order='F')
            hessian[:,column] = obj.evaluate(d['delta'],basis).hvp.reshape(-1,order='F')
        np.testing.assert_allclose(hessian,hessian.T,rtol=0,atol=2e-13)
        np.testing.assert_allclose(obj.GH,d['hidden'].T@d['hidden']/len(d['hidden']),rtol=0,atol=2e-13)
        np.testing.assert_allclose(obj.GP,d['protected'].T@d['protected']/len(d['protected']),rtol=0,atol=2e-13)
        eigenvalues,eigenvectors = np.linalg.eigh(obj.Q)
        invsqrt = (eigenvectors/np.sqrt(eigenvalues))@eigenvectors.T
        S = np.kron(np.eye(obj.c),invsqrt)
        eigen = np.linalg.eigvalsh(S@hessian@S)
        gamma = float(np.linalg.eigvalsh(invsqrt@obj.GH@invsqrt).max())
        self.assertGreaterEqual(float(eigen.min()),1-2e-12)
        self.assertLessEqual(float(eigen.max()),1+gamma/2+2e-12)
        noncommuting = float(np.linalg.norm(obj.GH@obj.Q-obj.Q@obj.GH))
        self.assertGreater(noncommuting,1e-3)
        OBSERVATIONS['whitened_spectrum'] = dict(d=obj.d,c=obj.c,dc=count,
            actual_eigenvalues=eigen.tolist(),gamma=gamma,lower_bound=1.0,
            upper_bound=1+gamma/2,condition_number=float(eigen.max()/eigen.min()),
            condition_number_bound=1+gamma/2,GH_Q_commutator_frobenius=noncommuting,atol=2e-12)

    def test_negative_controls_reject_wrong_normalization_ridge_and_softmax(self):
        d = self.data
        correct = central_full_vocabulary(d,d['delta'])[1]
        local = self.obj.evaluate(d['delta']).local
        penalty = d['beta']*d['protected'].T@(d['protected']@d['delta'])/len(d['protected'])
        ridge = d['ridge']*d['delta']
        ce = sum((x.ce_gradient_sum for x in local),np.zeros_like(ridge))/len(d['hidden'])
        nonempty = [x for x in local if x.training_rows]
        local_means = sum((x.ce_gradient_sum/x.training_rows for x in nonempty),np.zeros_like(ridge))/len(nonempty)
        selected = d['logits'][:,d['classes']]+d['hidden']@d['delta']
        selected -= selected.max(axis=1,keepdims=True)
        q = np.exp(selected); q /= q.sum(axis=1,keepdims=True)
        selected_targets = (d['labels'][:,None] == d['classes'][None,:]).astype(float)
        wrong = dict(equal_weight_local_means=local_means+penalty+ridge,
            ridge_per_cell=ce+penalty+len(local)*ridge,
            renormalized_selected_softmax=d['hidden'].T@(q-selected_targets)/len(d['hidden'])+penalty+ridge,
            protection_divided_by_training_N=ce+penalty*len(d['protected'])/len(d['hidden'])+ridge)
        observations = {}
        for name, gradient in wrong.items():
            error = float(np.linalg.norm(gradient-correct))
            self.assertGreater(error,1e-3,name)
            with self.assertRaises(AssertionError):
                np.testing.assert_allclose(gradient,correct,rtol=0,atol=2e-12)
            observations[name] = dict(rejected=True,gradient_frobenius_error=error)
        OBSERVATIONS['negative_controls'] = observations

    def test_global_count_and_ordered_class_contracts(self):
        d = self.data
        no_training = Cell(d['hidden'][:0],d['logits'][:0],d['labels'][:0],d['protected'],d['classes'])
        no_protection = Cell(d['hidden'],d['logits'],d['labels'],d['protected'][:0],d['classes'])
        reordered = Cell(d['hidden'],d['logits'],d['labels'],d['protected'],d['classes'][::-1])
        for cells in ([no_training],[no_protection],[d['cells'][0],reordered]):
            with self.assertRaises(ValueError):
                CellObjective(cells,d['beta'],d['ridge'])
        OBSERVATIONS['contracts'] = dict(empty_global_training_rejected=True,
            empty_global_protection_rejected=True,inconsistent_ordered_classes_rejected=True)

    def test_finite_huge_hidden_rejects_overflow_before_usable_Q(self):
        cell = Cell(np.array([[1e200]]),np.array([[0.,0.]]),np.array([0]),
                    np.array([[1.]]),np.array([0]))
        target = CellObjective.__new__(CellObjective)
        with self.assertRaises(FloatingPointError):
            target.__init__([cell],0.7,0.3)
        self.assertFalse(hasattr(target,'Q'))
        self.assertFalse(hasattr(target,'GH'))
        self.assertFalse(hasattr(target,'GP'))
        OBSERVATIONS['finite_gram_overflow'] = dict(finite_hidden_value=1e200,
            rejected=True,usable_global_grams_or_Q_left=False)


def source_pin(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def json_new(path, value):
    with path.open('x',encoding='utf-8') as stream:
        json.dump(value,stream,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    here = Path(__file__).resolve().parent
    source_paths = [here/'cell_ce_reference.py',Path(__file__).resolve()]
    before = {p.name:source_pin(p) for p in source_paths}
    data = fixture()
    inputs = {k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in data.items() if k != 'cells'}
    inputs['seed'] = SEED
    inputs['training_shards'] = [1,7,3,0,0]
    inputs['protection_shards'] = [5,0,2,1,0]
    json_new(args.out/'SYNTHETIC_INPUTS.json',inputs)
    log = io.StringIO()
    tick = time.perf_counter()
    result = unittest.TextTestRunner(stream=log,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(CellCERisks))
    seconds = time.perf_counter()-tick
    with (args.out/'RUN.log').open('x',encoding='utf-8') as stream:
        stream.write(log.getvalue())
    after = {p.name:source_pin(p) for p in source_paths}
    report = dict(schema='pft.cell-ce-reference.synthetic-risk-validation.v1',
        scope='Single-process NumPy logical shards on deterministic synthetic data only.',
        passed=result.wasSuccessful() and before == after,
        tests_run=result.testsRun,failures=[dict(test=str(t),detail=detail) for t,detail in result.failures],
        errors=[dict(test=str(t),detail=detail) for t,detail in result.errors],
        skipped=[dict(test=str(t),reason=reason) for t,reason in result.skipped],
        source_pins_before=before,source_pins_after=after,sources_unchanged=before == after,
        python=platform.python_version(),numpy=np.__version__,fixture_seed=SEED,
        inputs=source_pin(args.out/'SYNTHETIC_INPUTS.json'),log=source_pin(args.out/'RUN.log'),
        observations=OBSERVATIONS,local_validation_seconds=seconds,
        model_loaded=False,natural_cache_loaded=False,final_test_loaded=False,
        remote_task_started=False,git_operation=False,real_distributed_training=False,
        training_or_network_speed_claim=False)
    json_new(args.out/'REPORT.json',report)
    print(log.getvalue(),end='')
    print(json.dumps(dict(passed=report['passed'],tests_run=result.testsRun,
                         report=str(args.out/'REPORT.json'),report_pin=source_pin(args.out/'REPORT.json'))))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
