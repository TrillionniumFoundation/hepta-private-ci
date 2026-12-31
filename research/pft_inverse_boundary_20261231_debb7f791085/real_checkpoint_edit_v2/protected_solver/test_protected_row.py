"""Small numerical correctness checks; these are not model-quality experiments."""

import copy
import json
import math
from pathlib import Path
import time
import unittest

import numpy as np

from protected_row import Policy, array_id, local_statistics, merge_statistics, protected_solve, row_candidate
from independent_checks import check_factors, check_sharded_solution, fp32_row_error_bound


class ProtectedRowTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy(0.0, 1e-12, 1e-12, 1e-12, 10.0)

    def test_nonzero_parent_preserved_in_total_adapter(self):
        base = np.array([[0.5, -0.25, 0.125]], dtype=np.float32)
        pa = np.array([[0.0625, 0.125, -0.0625]], dtype=np.float32)
        pb, bias = np.array([[2.0]], dtype=np.float32), np.array([0.25], dtype=np.float32)
        k, h = np.eye(3, dtype=np.float32)[:, :1], np.eye(3, dtype=np.float32)[:, 1:]
        y = np.array([[0.5, 0.125]])
        candidate = row_candidate(base, pa, pb, bias, k, h, y, self.policy)
        np.testing.assert_array_equal(candidate['delta_f64'], [[0.0, 0.25, -0.125]])
        np.testing.assert_array_equal(candidate['A_f32'], [[0.125, 0.5, -0.25]])
        report = check_factors(base, pa, pb, candidate['A_f32'], candidate['B_f32'], bias, k, h, y, 1e-12, 1e-12, 10)
        self.assertEqual(report['checks'], {'original_protection': True, 'original_write': True, 'update_norm': True})
        damaged = candidate['A_f32'].copy()
        damaged[0, 0] += 0.125
        bad = check_factors(base, pa, pb, damaged, candidate['B_f32'], bias, k, h, y, 1e-12, 1e-12, 10)
        self.assertFalse(bad['accepted_stored_effective_row'])

    def test_full_protection_allows_only_zero_increment(self):
        d, report = protected_solve(np.eye(3), np.eye(3), np.ones((1, 3)), self.policy)
        np.testing.assert_array_equal(d, np.zeros((1, 3)))
        self.assertEqual((report['nullity_k'], report['accepted_float64_proposal']), (0, False))
        d, report = protected_solve(np.eye(3), np.eye(3), np.zeros((1, 3)), self.policy)
        self.assertTrue(report['accepted_float64_proposal'])

    def test_inconsistent_writes_are_rejected(self):
        d, report = protected_solve(np.zeros((2, 0)), np.array([[1, 1], [0, 0]]), np.array([[1, 2]]), self.policy)
        np.testing.assert_allclose(d, [[1.5, 0.0]], atol=1e-14)
        self.assertFalse(report['accepted_float64_proposal'])
        self.assertAlmostEqual(report['write_max_abs'], 0.5)

    def test_truncated_protection_is_checked_against_original(self):
        policy = Policy(0, 1e-6, 1e-10, 1e-12, 2)
        _, report = protected_solve(np.diag([1, 1e-8]), np.array([[0], [1]]), np.ones((1, 1)), policy)
        self.assertEqual(report['rank_k'], 1)
        self.assertEqual(report['discarded_k_spectral'], 1e-8)
        self.assertFalse(report['checks']['original_protection'])

    def test_truncated_write_direction_is_not_silently_accepted(self):
        _, report = protected_solve(np.zeros((2, 0)), np.diag([1, 1e-8]), np.array([[0, 1]]), Policy(0, 1e-6, 1e-12, 1e-12, 1e9))
        self.assertEqual(report['rank_projected_features'], 1)
        self.assertFalse(report['checks']['original_write'])

    def test_norm_budget_is_enforced(self):
        _, report = protected_solve(np.zeros((2, 0)), np.eye(2), np.array([[0.25, 0]]), Policy(0, 1e-12, 1e-12, 1e-12, 0.1))
        self.assertFalse(report['checks']['update_norm'])

    def test_nonzero_tiny_increment_cannot_pass_zero_norm_budget(self):
        _, report = protected_solve(np.zeros((1, 0)), np.ones((1, 1)), np.array([[1e-200]]), Policy(0, 1e-12, 0, 0, 0))
        self.assertGreater(report['delta_frobenius'], 0)
        self.assertFalse(report['checks']['update_norm'])

    def test_serialized_f32_can_fail_after_f64_success(self):
        zero = np.zeros((1, 1), dtype=np.float32)
        one = np.ones((1, 1), dtype=np.float32)
        k, bias, y = np.zeros((1, 0), dtype=np.float32), np.zeros(1, dtype=np.float32), np.array([[0.1]])
        candidate = row_candidate(zero, zero, one, bias, k, one, y, self.policy)
        self.assertTrue(candidate['report']['accepted_float64_proposal'])
        report = check_factors(zero, zero, one, candidate['A_f32'], candidate['B_f32'], bias, k, one, y, 1e-12, 1e-12, 10)
        self.assertFalse(report['accepted_stored_effective_row'])
        self.assertGreater(report['write_max_abs'], 1e-9)

    def test_weighted_shard_merge_matches_raw_augmented_least_squares(self):
        basis = np.array([[1.0, 1.0], [0, 2], [0, 0]])
        h = np.array([[1, 2, -1, 3, 0, 1, -2], [2, 1, 1, -1, 3, 0, 2], [1, 1, 1, 1, 1, 1, 1]], dtype=float)
        r, weights = np.array([[1, -1, 0.25, 2, -0.5, 1, 0.75]]), np.array([0.1, 0.2, 0.3, 0.05, 0.07, 0.11, 0.17])
        context = dict(parent='frozen-parent', features='frozen-panel', targets='fixed-targets', protection='joint-protection', basis=array_id(basis))
        shards = [local_statistics(basis, h[:, :2], r[:, :2], weights[:2], ['a', 'b'], context, 'first'),
                  local_statistics(basis, h[:, 2:], r[:, 2:], weights[2:], ['c', 'd', 'e', 'f', 'g'], context, 'second')]
        prior, ridge = np.array([0.4, -0.2]), 0.3
        z, report = merge_statistics(shards[::-1], basis, prior, ridge, 0, 1e-14)
        design = np.vstack([np.sqrt(weights)[:, None]*(h.T@basis), math.sqrt(ridge)*basis])
        target = np.concatenate([np.sqrt(weights)*r[0], math.sqrt(ridge)*(basis@prior)])
        direct = np.linalg.lstsq(design, target, rcond=None)[0]
        np.testing.assert_allclose(z, direct, rtol=1e-12, atol=1e-12)
        checked = check_sharded_solution(basis, z, np.array([[0], [0], [1]]), h, r, weights, prior, ridge, 1e-12, 1e-12, 10)
        self.assertTrue(checked['accepted_raw_quadratic_checks'])
        corrupted = check_sharded_solution(basis, z+0.1, np.array([[0], [0], [1]]), h, r, weights, prior, ridge, 1e-12, 1e-12, 10)
        self.assertFalse(corrupted['accepted_raw_quadratic_checks'])
        self.assertFalse(report['original_observations_checked'])
        self.assertGreater(np.max(np.abs(h.T@basis@z-r[0])), 0.1)
        np.testing.assert_array_equal(np.array([0, 0, 1])@basis@z, 0)
        duplicate = [shards[0], shards[0]]
        with self.assertRaises(ValueError):
            merge_statistics(duplicate, basis, prior, ridge, 0, 1e-14)
        changed = copy.deepcopy(shards[1])
        changed['sample_ids'][0] = 'a'
        with self.assertRaises(ValueError):
            merge_statistics([shards[0], changed], basis, prior, ridge, 0, 1e-14)
        changed = copy.deepcopy(shards[1])
        changed['context']['parent'] = 'different-parent'
        with self.assertRaises(ValueError):
            merge_statistics([shards[0], changed], basis, prior, ridge, 0, 1e-14)

    def test_fp32_bound_covers_sequential_row_rounding_example(self):
        base = np.array([[2**24, 1, -2**24, 0.125]], dtype=np.float32)
        a, b, bias = np.array([[0.25, -0.125, 0.5, 0.0625]], dtype=np.float32), np.array([[0.5]], dtype=np.float32), np.array([0.125], dtype=np.float32)
        h = np.array([[1], [1], [1], [1]], dtype=np.float32)
        base_dot = np.float32(0)
        adapter_dot = np.float32(0)
        for i in range(h.shape[0]):
            base_dot = np.float32(base_dot + np.float32(base[0, i]*h[i, 0]))
            adapter_dot = np.float32(adapter_dot + np.float32(a[0, i]*h[i, 0]))
        out = np.float32(np.float32(base_dot+bias[0]) + np.float32(b[0, 0]*adapter_dot))
        ideal = math.fsum([float(bias[0])] + [float(base[0, i])*float(h[i, 0]) for i in range(h.shape[0])] + [float(b[0, 0])*float(a[0, i])*float(h[i, 0]) for i in range(h.shape[0])])
        error = abs(float(out)-ideal)
        self.assertGreater(error, 0)
        self.assertLessEqual(error, float(fp32_row_error_bound(base, a, b, bias, h)[0, 0]))

    def test_finite_inputs_with_overflow_cannot_be_accepted(self):
        basis = np.array([[1e308]])
        context = dict(parent='p', features='h', targets='t', protection='k', basis=array_id(basis))
        with np.errstate(over='ignore', invalid='ignore'):
            with self.assertRaises(ValueError):
                local_statistics(basis, np.array([[2.0]]), np.array([[1.0]]), np.ones(1), ['a'], context, 'o')
            with self.assertRaises((ValueError, OverflowError)):
                check_sharded_solution(np.eye(2), np.array([2, 2]), np.zeros((2, 0)), np.array([[1e308], [-1e308]]), np.zeros((1, 1)), np.ones(1), np.zeros(2), 0, 1e-12, 1e-12, 3)


if __name__ == '__main__':
    start, cpu_start = time.perf_counter(), time.process_time()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ProtectedRowTests))
    report = {'scope': 'small_synthetic_numerical_correctness_only', 'tests': result.testsRun,
              'failures': len(result.failures), 'errors': len(result.errors), 'skipped': len(result.skipped),
              'successful': result.wasSuccessful(), 'wall_seconds': time.perf_counter()-start,
              'cpu_seconds': time.process_time()-cpu_start,
              'numpy_version': np.__version__, 'torch_row_check_executed': False,
              'real_checkpoint_edited': False, 'physical_multinode_executed': False}
    Path(__file__).with_name('NUMERICAL_CHECK_RESULTS.json').write_text(json.dumps(report, indent=2)+'\n')
    raise SystemExit(0 if result.wasSuccessful() else 1)
