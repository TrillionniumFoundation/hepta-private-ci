"""Independent synthetic audit; no checkpoint or actual-case input reads."""
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import unittest
import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits
import path_probability_floor as inherited
from original_space_dual import original_space_dual

RECORDS = []


class IndependentChecks(unittest.TestCase):
    def test_full_space_dual_scalar_closed_solution_non_diagonal_metric(self):
        h = np.array([[.4, 1., -.3]])
        p = np.array([[1., 1., 0.]])
        q = np.array([[2., .2, .1], [.2, 1.6, -.1], [.1, -.1, .9]])
        z, y, s = np.zeros((1, 4)), np.array([0]), np.array([0])
        inverse = np.linalg.solve(q, np.eye(3))
        gamma = inverse-inverse@p.T@np.linalg.solve(p@inverse@p.T, p@inverse)
        threshold = math.log(3*.95/.05)
        oracle_energy = threshold**2/(2*float((h@gamma@h.T)[0, 0]))
        update, solved = inherited.solve_probability_floor(h, z, y, s, p, q)
        self.assertTrue(solved['accepted'], solved)
        checked = original_space_dual(h, z, y, s, update, solved['multiplier'], p, q)
        self.assertLessEqual(checked['strict_equality_lower_diagnostic'], oracle_energy+1e-8)
        self.assertLess(abs(solved['energy']-oracle_energy), 2e-6*oracle_energy)
        self.assertLessEqual(checked['relative_strict_equality_gap_diagnostic'], 2e-6)
        RECORDS.append({'name': self._testMethodName, 'oracle_energy': oracle_energy, 'diagnostic': checked})

    def test_tiny_protection_residual_does_not_validate_rotated_tangent_bound(self):
        a = math.log(.95/.05)
        epsilon = 5e-12
        n = np.array([[-epsilon], [math.sqrt(1-epsilon**2)]])
        h, p = np.array([[1e11, 1.]]), np.array([[1., 0.]])
        gain = float((h@n)[0, 0])
        value, mu = a/gain, a/(gain*gain*.05)
        update = n*value
        original_oracle_energy = a*a/2
        rotated_tangent_energy = value*value/2
        self.assertLess(float(np.max(np.abs(p@update))), 1e-8)
        self.assertGreater(rotated_tangent_energy, original_oracle_energy*3.9)
        checked = original_space_dual(h, np.zeros((1, 2)), np.array([0]), np.array([0]), update, mu, p)
        self.assertLessEqual(checked['strict_equality_lower_diagnostic'], original_oracle_energy+1e-8)
        self.assertLess(checked['equality_multiplier_dot_P_U'], -1.)
        RECORDS.append({'name': self._testMethodName, 'original_oracle_energy': original_oracle_energy,
                        'rotated_tangent_energy': rotated_tangent_energy, 'diagnostic': checked})

    def test_joint_path_beats_equal_probability_with_unequal_feature_cost(self):
        scales = np.array([.4, 1., 2., 5.])
        h, z, y, s = np.diag(scales), np.zeros((4, 3)), np.zeros(4, dtype=int), np.array([0])
        update, solved = inherited.solve_probability_floor(h, z, y, s)
        self.assertTrue(solved['accepted'], solved)
        equal_probability = math.exp(math.log(.95)/4)
        equal_update = np.log(2*equal_probability/(1-equal_probability))/scales
        equal_energy = float(equal_update@equal_update/2)
        def oracle_loss(v):
            shift = scales*v
            return float(np.sum(np.logaddexp(shift, math.log(2))-shift))
        oracle = minimize(lambda v: float(v@v/2), np.zeros(4), method='SLSQP',
                          constraints=[{'type': 'ineq', 'fun': lambda v: -math.log(.95)-oracle_loss(v)}],
                          options={'ftol': 1e-12, 'maxiter': 1000})
        self.assertTrue(oracle.success, oracle.message)
        self.assertLess(abs(solved['energy']-oracle.fun), 2e-6*oracle.fun)
        self.assertLess(solved['energy'], .85*equal_energy)
        checked = original_space_dual(h, z, y, s, update, solved['multiplier'])
        RECORDS.append({'name': self._testMethodName, 'same_rho': .95, 'joint_energy': solved['energy'],
                        'equal_probability_energy': equal_energy, 'SLSQP_energy': float(oracle.fun),
                        'joint_per_token_probabilities': solved['conditional_target_probabilities_F64'],
                        'diagnostic': checked})

    def test_original_logit_rounding_rejects_swallowed_updates(self):
        update, record = inherited.solve_probability_floor(
            np.ones((1, 1)), np.full((1, 3), 1e18), np.array([0]), np.array([0]))
        self.assertIsNone(update)
        self.assertFalse(record['accepted'])
        self.assertEqual(record['status'], 'final_original_coordinate_gates_rejected')
        self.assertGreater(record['original_full_vocabulary_loss'], record['alpha'])
        RECORDS.append({'name': self._testMethodName, 'status': record['status'],
                        'loss': record['original_full_vocabulary_loss'], 'alpha': record['alpha']})

    def test_conflicting_identical_prefixes_have_positive_entropy_floor(self):
        h, z, y, s = np.ones((2, 1)), np.zeros((2, 3)), np.array([0, 1]), np.array([0, 1])
        entropy_floor = 2*math.log(2)
        self.assertGreater(entropy_floor, -math.log(.95))
        rng = np.random.default_rng(61220)
        measured = []
        for candidate in rng.normal(size=(64, 1, 2))*10:
            current = z.copy(); current[:, s] += h@candidate
            loss = float(np.sum(logsumexp(current, axis=1)-current[np.arange(2), y]))
            self.assertGreater(loss, entropy_floor-1e-12)
            measured.append(loss)
        RECORDS.append({'name': self._testMethodName, 'analytic_nll_floor': entropy_floor,
                        'path_probability_supremum': .25, 'sampled_minimum_nll': min(measured),
                        'sampling_checks_are_not_the_proof': True})


if __name__ == '__main__':
    started = time.perf_counter()
    with threadpool_limits(limits=1):
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(IndependentChecks))
    root = Path(__file__).resolve().parent
    report = {'schema': 'pft.path-floor-independent-review.v1', 'passed': result.wasSuccessful(),
              'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
              'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__,
              'seconds': time.perf_counter()-started, 'records': RECORDS,
              'actual_case_reads': 0, 'actual_model_forwards': 0,
              'source_sha256': {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                               for name in ['path_probability_floor.py', 'original_space_dual.py', 'independent_review.py']}}
    (root/'independent_review_results.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
