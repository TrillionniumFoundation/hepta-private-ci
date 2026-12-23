"""Regression checks for observed failures and their guarded replacements."""
import unittest

import numpy as np

from stable_updates import EditRefused, SquareRootRidge, strict_edit


class StableUpdateTests(unittest.TestCase):
    def test_roundoff_direction_cannot_make_a_huge_approximately_zero_edit(self):
        protected = np.ones((3, 1))
        result = strict_edit(np.zeros((1, 3)), protected, [[1e-12]], protected)
        self.assertEqual(result.status, 'approximate_no_op')
        self.assertEqual(result.available_numerical_rank, 0)
        np.testing.assert_array_equal(result.delta, np.zeros((1, 3)))
        with self.assertRaises(EditRefused):
            strict_edit(np.zeros((1, 3)), protected, [[1e-12]], protected,
                        target_atol=0, target_rtol=1e-15)

    def test_compatible_and_conflicting_dependent_targets(self):
        protected = np.array([[1.], [0.], [0.]])
        keys = np.array([[1., 2.], [1., 2.], [0., 0.]])
        result = strict_edit(np.zeros((1, 3)), keys, [[3., 6.]], protected)
        np.testing.assert_allclose(result.delta, [[0., 3., 0.]], atol=1e-12)
        self.assertEqual(result.status, 'resolved_edit')
        np.testing.assert_array_equal(result.candidate_weight, result.delta)
        self.assertLessEqual(result.protected_residual, 1e-12)
        with self.assertRaises(EditRefused):
            strict_edit(np.zeros((1, 3)), keys, [[3., 7.]], protected)

    def test_rounded_candidate_must_preserve_protected_outputs(self):
        weight = np.array([[2.**53, 0.]])
        keys = np.array([[0.], [1.]])
        protected = np.ones((2, 1))
        # The algebraic minimum-norm edit is approximately (1,-1), but adding
        # the first component to 2**53 rounds it away. The installed candidate
        # changes the protected output by -1 despite delta@protected ~ 0.
        with self.assertRaisesRegex(EditRefused, 'actual target or preservation'):
            strict_edit(weight, keys, [[-1.]], protected,
                        preserve_rtol=0., preserve_atol=1e-12)
        np.testing.assert_array_equal(weight, [[2.**53, 0.]])

    def test_norm_budget_also_bounds_the_stored_increment(self):
        weight = np.array([[2.**53, -2.**53]])
        keys, protected = np.ones((2, 1)), np.empty((2, 0))
        admitted = strict_edit(weight, keys, [[2.1]], protected,
                               target_rtol=0., target_atol=1.)
        self.assertLess(admitted.update_frobenius_norm, 1.6)
        self.assertGreater(admitted.stored_update_frobenius_norm, 1.6)
        np.testing.assert_array_equal(admitted.candidate_weight-weight, [[2., 1.]])
        with self.assertRaisesRegex(EditRefused, 'stored update exceeds'):
            strict_edit(weight, keys, [[2.1]], protected, target_rtol=0.,
                        target_atol=1., max_update_norm=1.6)

    def test_near_protected_direction_reports_scale_and_enforces_budget(self):
        protected, keys = np.array([[1.], [0.]]), np.array([[1.], [1e-8]])
        result = strict_edit(np.zeros((1, 2)), keys, [[1.]], protected)
        self.assertAlmostEqual(result.smallest_resolved_singular_value, 1e-8)
        self.assertAlmostEqual(result.update_frobenius_norm, 1e8)
        with self.assertRaises(EditRefused):
            strict_edit(np.zeros((1, 2)), keys, [[1.]], protected, max_update_norm=1e6)

    def test_large_feature_sequence_matches_batch_svd(self):
        learner = SquareRootRidge.initialize(1, 1, 1., 'fixed')
        learner.update([[1e8]], [[1.]], 'fixed')
        learner.update([[1e8]], [[3.]], 'fixed')
        reference = np.linalg.lstsq([[1.], [1e8], [1e8]], [[0.], [1.], [3.]], rcond=None)[0].T
        np.testing.assert_allclose(learner.weight, reference, rtol=1e-14, atol=0)
        self.assertGreater(learner.r[0, 0], 0)

    def test_information_identities_and_shuffled_sequence(self):
        rng = np.random.default_rng(714)
        x, y = rng.normal(size=(12, 100)), rng.normal(size=(3, 100))
        design = np.vstack((np.sqrt(.3)*np.eye(12), x.T))
        labels = np.vstack((np.zeros((12, 3)), y.T))
        reference = np.linalg.lstsq(design, labels, rcond=None)[0].T
        for order in (np.arange(100), rng.permutation(100)):
            learner = SquareRootRidge.initialize(12, 3, .3, 'fixed')
            for subset in np.array_split(order, 10):
                learner.update(x[:, subset], y[:, subset], 'fixed')
            np.testing.assert_allclose(learner.r.T@learner.r, .3*np.eye(12)+x@x.T, rtol=2e-13, atol=1e-12)
            np.testing.assert_allclose(learner.r.T@learner.z, x@y.T, rtol=2e-13, atol=1e-12)
            np.testing.assert_allclose(learner.weight, reference, rtol=2e-12, atol=1e-13)

    def test_failed_batch_retains_all_state(self):
        learner = SquareRootRidge.initialize(1, 1, 1., 'fixed')
        learner.update([[2.]], [[3.]], 'fixed')
        before = learner.r.copy(), learner.z.copy(), learner.weight.copy(), learner.observations
        for x, y in [([[float('inf')]], [[1.]]),
                     (np.full((1, 4), 1e308), np.full((1, 4), 1e308))]:
            with self.assertRaises((ValueError, EditRefused)):
                learner.update(x, y, 'fixed')
            np.testing.assert_array_equal(learner.r, before[0])
            np.testing.assert_array_equal(learner.z, before[1])
            np.testing.assert_array_equal(learner.weight, before[2])
            self.assertEqual(learner.observations, before[3])


if __name__ == '__main__':
    unittest.main(verbosity=2)
