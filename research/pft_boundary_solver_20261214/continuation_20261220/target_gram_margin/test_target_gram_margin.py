"""Synthetic original-coordinate oracles; never reads saved model candidates."""
import unittest
from unittest.mock import patch
import numpy as np
from numpy.testing import assert_allclose
from scipy.optimize import LinearConstraint, minimize
from target_gram_margin import ReductionRejected, _factor_psd, solve_target_gram_margin


def original_coordinate_oracle(h, z, y, tokens, p):
    d, k = h.shape[1], len(tokens)
    lookup = {int(token): col for col, token in enumerate(tokens)}
    rows, bounds = [], []
    for step, target in enumerate(y):
        for rival in range(z.shape[1]):
            if rival == target:
                continue
            row = np.zeros((d, k))
            row[:, lookup[int(target)]] = h[step]
            if rival in lookup:
                row[:, lookup[rival]] -= h[step]
            rows.append(row.ravel(order='F'))
            bounds.append(z[step, rival] - z[step, target] + 1.)
    constraints = [LinearConstraint(np.asarray(rows), bounds, np.inf)]
    if len(p):
        constraints.append(LinearConstraint(np.kron(np.eye(k), p), 0., 0.))
    result = minimize(lambda x: x @ x / 2, np.zeros(d*k), jac=lambda x: x,
                      method='SLSQP', constraints=constraints,
                      options={'ftol': 1e-12, 'maxiter': 3000})
    if not result.success:
        raise AssertionError(result.message)
    return result.x.reshape(d, k, order='F'), float(result.fun)


def solve_partition(h, z, y, tokens, p, cut):
    return solve_target_gram_margin([h[:, :cut], h[:, cut:]],
                                    [p[:, :cut], p[:, cut:]], z, y, tokens)


class TargetGramTests(unittest.TestCase):
    def test_independent_full_vocabulary_original_coordinate_slsqp(self):
        for seed, targets, writable in [(31, [0, 3, 0], [3, 0]),
                                        (32, [2, 1], [2, 0, 1]),
                                        (33, [1, 0, 2], [0, 1, 2])]:
            with self.subTest(seed=seed):
                rng = np.random.default_rng(seed)
                h, p = rng.normal(size=(len(targets), 7)), rng.normal(size=(2, 7))
                z = rng.normal(size=(len(targets), 5))
                expected, energy = original_coordinate_oracle(h, z, targets, writable, p)
                for cut in [1, 3, 6]:
                    blocks, result = solve_partition(h, z, targets, writable, p, cut)
                    self.assertTrue(result['accepted'], result)
                    assert_allclose(np.vstack(blocks), expected, atol=3e-7, rtol=3e-7)
                    assert_allclose(result['energy'], energy, atol=1e-8, rtol=1e-7)
                    self.assertLessEqual(result['reduced_variables'], len(targets)*len(writable))

    def test_rank_deficient_target_range_remains_feasible(self):
        h = np.array([[1., 0.], [1., 0.]])
        z = np.array([[0., 1., -3.], [2., 0., -3.]])
        blocks, result = solve_partition(h, z, [0, 0], [0, 1], np.empty((0, 2)), 1)
        self.assertTrue(result['accepted'], result)
        self.assertEqual(result['target_spectrum']['rank'], 1)
        assert_allclose(np.vstack(blocks), [[1., -1.], [0., 0.]], atol=1e-9)

    def test_redundant_protection_rows_use_verified_pseudoinverse(self):
        h = np.array([[0., 1., 0.], [0., 0., 1.]])
        p = np.array([[1., 0., 0.], [2., 0., 0.], [0., 0., 0.]])
        blocks, result = solve_partition(h, np.zeros((2, 3)), [0, 1], [0, 1], p, 1)
        self.assertTrue(result['accepted'], result)
        self.assertEqual(result['protection_spectrum']['rank'], 1)
        assert_allclose(p @ np.vstack(blocks), 0., atol=1e-12)

    def test_conflicting_target_rejected_without_regularization(self):
        blocks, result = solve_partition(np.array([[1., 0.], [1., 0.]]), np.zeros((2, 3)),
                                          [0, 1], [0, 1], np.empty((0, 2)), 1)
        self.assertIsNone(blocks)
        self.assertFalse(result['accepted'])
        self.assertIn('infeasible', result['solver']['status'])
        self.assertFalse(result['jitter_added'])

    def test_zero_rank_feasible_and_nonrepresentable(self):
        for z, accepted in [(np.array([[3., 0.]]), True), (np.array([[0., 0.]]), False)]:
            blocks, result = solve_partition(np.array([[1., 2.]]), z, [0], [0], np.eye(2), 1)
            self.assertEqual(result['accepted'], accepted, result)
            self.assertEqual(result['coordinator_solver_calls'], 0)
            if accepted:
                assert_allclose(np.vstack(blocks), 0., atol=0.)
            else:
                self.assertIn('not_representable', result['status'])

    def test_gram_squared_conditioning_cannot_silently_drop_a_real_mode(self):
        blocks, result = solve_partition(np.eye(2), np.zeros((2, 3)), [0, 1], [0, 1],
                                          np.diag([1., 1e-10]), 1)
        self.assertIsNone(blocks)
        self.assertIn('discarded_mode_resolved_in_original_features', result['status'])
        blocks, result = solve_partition(np.diag([1., 1e-10]), np.zeros((2, 3)), [0, 1], [0, 1],
                                          np.empty((0, 2)), 1)
        self.assertIsNone(blocks)
        self.assertIn('discarded_mode_resolved_in_original_features', result['status'])

    def test_non_psd_and_ambiguous_rank_are_rejected(self):
        for matrix, reason in [(np.diag([1., -1e-3]), 'non_psd'),
                               (np.diag([1., 1e-13]), 'ambiguous_numeric_rank')]:
            with self.assertRaisesRegex(ReductionRejected, reason):
                _factor_psd(matrix, 'test', 1e-12)

    def test_full_50304_vocabulary(self):
        h, p = np.eye(2, 4), np.array([[0., 0., 1., 0.]])
        z = np.full((2, 50304), -5.)
        z[0, [285, 0, 50303]] = [0., 3., 4.]
        z[1, [0, 285, 40000]] = [0., 3., 4.]
        blocks, result = solve_partition(h, z, [285, 0], [285, 0], p, 2)
        self.assertTrue(result['accepted'], result)
        candidate = z.copy()
        candidate[:, [285, 0]] += h @ np.vstack(blocks)
        self.assertEqual(candidate.argmax(1).tolist(), [285, 0])

    def test_no_original_width_dense_identity_or_null_basis(self):
        rng = np.random.default_rng(41)
        h, p = rng.normal(size=(3, 64)), rng.normal(size=(2, 64))
        seen, original_eye = [], np.eye
        def tracked_eye(n, *args, **kwargs):
            seen.append(n)
            return original_eye(n, *args, **kwargs)
        with patch('numpy.eye', side_effect=tracked_eye):
            _, result = solve_partition(h, np.zeros((3, 4)), [0, 1, 0], [0, 1], p, 32)
        self.assertTrue(result['accepted'], result)
        self.assertTrue(seen)
        self.assertLessEqual(max(seen), 3)
        self.assertEqual(result['reduced_variables'], 6)
        self.assertEqual(result['baseline_free_variables'], 124)


if __name__ == '__main__':
    unittest.main(verbosity=2)
