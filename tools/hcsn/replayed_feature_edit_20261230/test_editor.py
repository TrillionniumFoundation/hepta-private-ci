"""Behavioral checks for cross-core finite replay compensation."""
import unittest

import numpy as np

from .editor import EditRejected, solve_replayed_readout


class ReplayedReadoutTests(unittest.TestCase):
    def test_changed_coordinates_preserve_old_outputs_and_new_target(self):
        prior = np.array([[1., 2., 3.]])
        old_k = np.array([[1., 0., 0.], [0., 1., 0.]])
        new_k = np.array([[2., 0., 0.], [0., 3., 0.]])
        a = np.vstack((new_k, [[0., 0., 1.]]))
        y = np.vstack((old_k @ prior.T, [[5.]]))
        before = prior.copy()
        for dtype, tolerance in (("float64", 1e-14), ("float32", 2e-6)):
            edited, info = solve_replayed_readout(prior, a, y, protected_rows=2,
                                                  storage_dtype=dtype, storage_atol=tolerance)
            np.testing.assert_allclose(a @ edited.T, y, atol=tolerance, rtol=0)
            self.assertGreater(np.max(abs(new_k @ prior.T-y[:2])), 1.)
            self.assertLessEqual(info["stored_protected_max_abs_residual"], tolerance)
        np.testing.assert_array_equal(prior, before)

    def test_incompatible_new_feature_alias_rejected(self):
        # Two histories become indistinguishable in the new representation.
        with self.assertRaisesRegex(EditRejected, "cannot realize"):
            solve_replayed_readout([[0., 0.]], [[1., 0.], [1., 0.]],
                                   [[1.], [2.]], protected_rows=2)

    def test_rank_truncation_cannot_silently_drop_target(self):
        with self.assertRaisesRegex(EditRejected, "cannot realize"):
            solve_replayed_readout([[0., 0.]], [[1., 0.], [0., 1e-14]],
                                   [[0.], [1.]], protected_rows=1)

    def test_storage_rounding_is_checked_after_materialization(self):
        with self.assertRaisesRegex(EditRejected, "stored candidate exceeds replay"):
            solve_replayed_readout([[0.]], [[1.]], [[np.pi]], protected_rows=1,
                                   storage_dtype="float32", storage_atol=1e-12)
        result, _ = solve_replayed_readout([[0.]], [[1.]], [[np.pi]], protected_rows=1,
                                           storage_dtype="float64", storage_atol=1e-12)
        self.assertEqual(result[0, 0], np.pi)

    def test_actual_update_budget_is_enforced(self):
        with self.assertRaisesRegex(EditRejected, "update budget"):
            solve_replayed_readout([[0.]], [[1.]], [[2.]], protected_rows=1,
                                   max_update_norm=1.)

    def test_minimum_change_has_no_unobservable_component(self):
        prior = np.array([[2., 3., 5.]])
        a = np.array([[1., 1., 0.]])
        edited, _ = solve_replayed_readout(prior, a, [[7.]], protected_rows=0,
                                           storage_dtype="float64", storage_atol=1e-13)
        np.testing.assert_allclose(edited-prior, [[1., 1., 0.]], atol=1e-14)

    def test_finite_replay_preservation_does_not_imply_holdout_preservation(self):
        # old feature x; new feature x squared. The anchor x=1 is preserved.
        edited, _ = solve_replayed_readout([[1.]], [[1.]], [[1.]], protected_rows=1,
                                           storage_dtype="float64")
        self.assertEqual((np.array([[1.]]) @ edited.T).item(), 1.)
        self.assertEqual((np.array([[4.]]) @ edited.T).item()-2., 2.)

    def test_nonfinite_and_complex_inputs_rejected(self):
        for feature in ([[np.inf]], [[np.nan]], [[1.+1j]]):
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                solve_replayed_readout([[0.]], feature, [[0.]], protected_rows=1)


if __name__ == "__main__":
    unittest.main()
