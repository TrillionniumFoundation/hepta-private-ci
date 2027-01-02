"""Independent behavioral constraints for the explicit linear-port editor.

Targets and protected spans are generated without importing model formulae.
These tests validate the editor's declared linear contract, not semantic ability.
"""

import unittest

import numpy as np

from editor import apply


class ProtectedEditorTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(681392)
        self.width = 14
        self.basis, _ = np.linalg.qr(self.rng.normal(size=(self.width, self.width)))
        self.original = self.rng.normal(scale=.15, size=(self.width, self.width))
        # Redundant, non-orthogonal anchors represent a rank-three protected span.
        mix = self.rng.normal(size=(3, 5))
        self.anchors = self.basis[:, :3] @ mix
        self.keys = self.basis[:, 3:6] + self.basis[:, :3] @ self.rng.normal(size=(3, 3))
        self.targets = self.original @ self.keys + self.rng.normal(scale=.2, size=(14, 3))

    def assert_mapping(self, matrix, keys, values, tolerance=2e-9):
        error = float(np.max(np.abs(matrix @ keys - values)))
        self.assertLessEqual(error, tolerance)

    def test_nonorthogonal_protection_and_new_targets(self):
        untouched = self.original.copy()
        edited, _ = apply(self.original, self.keys, self.targets, self.anchors,
                          tolerance=1e-9, dtype=np.float64)
        self.assert_mapping(edited, self.keys, self.targets)
        # Test unseen combinations of anchors, not merely the supplied columns.
        combinations = self.anchors @ self.rng.normal(size=(5, 19))
        self.assert_mapping(edited, combinations, self.original @ combinations)
        np.testing.assert_array_equal(self.original, untouched)

    def test_sequential_independent_write_preserves_earlier_write(self):
        first, _ = apply(self.original, self.keys, self.targets, self.anchors,
                         tolerance=1e-9, dtype=np.float64)
        next_keys = self.basis[:, 7:9] + self.basis[:, :3] @ self.rng.normal(size=(3, 2))
        next_targets = first @ next_keys + self.rng.normal(scale=.15, size=(14, 2))
        protected = np.column_stack((self.anchors, self.keys))
        second, _ = apply(first, next_keys, next_targets, protected,
                          tolerance=1e-9, dtype=np.float64)
        self.assert_mapping(second, next_keys, next_targets)
        self.assert_mapping(second, self.keys, self.targets)
        self.assert_mapping(second, self.anchors, self.original @ self.anchors)

    def test_consistent_duplicate_requests_are_feasible(self):
        keys = np.column_stack((self.keys[:, 0], self.keys[:, 0]))
        targets = np.column_stack((self.targets[:, 0], self.targets[:, 0]))
        edited, _ = apply(self.original, keys, targets, self.anchors,
                          tolerance=1e-9, dtype=np.float64)
        self.assert_mapping(edited, keys, targets)

    def test_conflicting_duplicate_requests_reject_without_mutation(self):
        untouched = self.original.copy()
        keys = np.column_stack((self.keys[:, 0], self.keys[:, 0]))
        targets = np.column_stack((self.targets[:, 0], self.targets[:, 0] + .25))
        with self.assertRaises(ValueError):
            apply(self.original, keys, targets, self.anchors,
                  tolerance=1e-9, dtype=np.float64)
        np.testing.assert_array_equal(self.original, untouched)

    def test_rewriting_a_protected_key_with_a_new_value_rejects(self):
        first, _ = apply(self.original, self.keys, self.targets, self.anchors,
                         tolerance=1e-9, dtype=np.float64)
        protected = np.column_stack((self.anchors, self.keys))
        with self.assertRaises(ValueError):
            apply(first, self.keys[:, :1], self.targets[:, :1] + .1, protected,
                  tolerance=1e-9, dtype=np.float64)

    def test_full_rank_protection_rejects_nontrivial_edit(self):
        with self.assertRaises(ValueError):
            apply(self.original, self.keys, self.targets, self.basis,
                  tolerance=1e-9, dtype=np.float64)

    def test_repeating_satisfied_request_is_idempotent(self):
        first, _ = apply(self.original, self.keys, self.targets, self.anchors,
                         tolerance=1e-9, dtype=np.float64)
        second, _ = apply(first, self.keys, first @ self.keys, self.anchors,
                          tolerance=1e-9, dtype=np.float64)
        np.testing.assert_array_equal(first, second)

    def test_float32_output_revalidates_the_returned_matrix(self):
        edited, _ = apply(self.original, self.keys, self.targets, self.anchors,
                          tolerance=2e-6, dtype=np.float32)
        self.assertEqual(edited.dtype, np.dtype(np.float32))
        self.assert_mapping(edited, self.keys, self.targets, tolerance=2e-6)
        self.assert_mapping(edited, self.anchors, self.original @ self.anchors,
                            tolerance=2e-6)

    def test_nonfinite_constraint_is_rejected(self):
        for position in (0, 1, 2, 3):
            arguments = [self.original.copy(), self.keys.copy(),
                         self.targets.copy(), self.anchors.copy()]
            arguments[position].flat[0] = np.nan
            with self.subTest(position=position), self.assertRaises(ValueError):
                apply(*arguments, tolerance=1e-9, dtype=np.float64)


    def test_satisfied_protected_request_does_not_amplify_projection_noise(self):
        original = np.array([[1e8, 0.]])
        key = np.array([[1.], [1.]])
        edited, receipt = apply(original, key, np.array([[1e8 + 1.]]), key,
                                dtype=np.float64)
        np.testing.assert_array_equal(edited, original)
        self.assertEqual(receipt["delta_frobenius"], 0.)
        self.assertEqual(receipt["retention_residual"], 0.)
        self.assertEqual(receipt["changed_coefficients"], 0)

    def test_near_protected_direction_rejects_at_original_key_scale(self):
        original = np.zeros((1, 2))
        for scale in (1e-100, 1., 1e100):
            for dtype in (np.float32, np.float64):
                key = scale * np.array([[1.], [1e-18]])
                anchors = scale * np.array([[1.], [0.]])
                with self.subTest(scale=scale, dtype=dtype):
                    with self.assertRaisesRegex(ValueError, "numerically unstable"):
                        apply(original, key, np.ones((1, 1)), anchors, dtype=dtype)
                    np.testing.assert_array_equal(original, np.zeros((1, 2)))

    def test_small_well_resolved_key_is_not_mistaken_for_projection_noise(self):
        original = np.zeros((1, 2))
        key = np.array([[0.], [1e-100]])
        anchors = np.array([[1.], [0.]])
        edited, receipt = apply(original, key, np.ones((1, 1)), anchors,
                                dtype=np.float64)
        self.assert_mapping(edited, key, np.ones((1, 1)))
        self.assert_mapping(edited, anchors, np.zeros((1, 1)))
        self.assertTrue(np.isfinite(receipt["delta_frobenius"]))

    def test_overflow_in_protection_cannot_escape_as_nan_receipt(self):
        original = np.zeros((1, 16))
        key = np.zeros((16, 1))
        key[:2, 0] = [1e-300, -1e-300]
        anchors = np.full((16, 1), 1e300)
        with self.assertRaisesRegex(ValueError, "numerically unstable"):
            apply(original, key, np.ones((1, 1)), anchors, dtype=np.float64)
        np.testing.assert_array_equal(original, np.zeros((1, 16)))

    def test_overflowing_initial_forward_rejects_without_mutation(self):
        original = np.array([[1e308, 1e308]])
        untouched = original.copy()
        with self.assertRaisesRegex(ValueError, "numerically unstable"):
            apply(original, np.ones((2, 1)), np.zeros((1, 1)),
                  np.empty((2, 0)), dtype=np.float64)
        np.testing.assert_array_equal(original, untouched)

    def test_zero_edit_still_checks_output_quantization(self):
        original = np.array([[1. / 3.]])
        with self.assertRaisesRegex(ValueError, "quantized edit"):
            apply(original, np.ones((1, 1)), original.copy(), np.ones((1, 1)),
                  tolerance=1e-12, dtype=np.float32)

    def test_algebraic_conflict_is_distinct_from_unstable_projection(self):
        with self.assertRaisesRegex(ValueError, "incompatible"):
            apply(np.zeros((1, 2)), np.array([[0., 0.], [1., 1.]]),
                  np.array([[1., 2.]]), np.array([[1.], [0.]]), dtype=np.float64)


    def test_complex_constraint_cannot_silently_discard_imaginary_part(self):
        key = np.array([[1j], [1 + 0j]])
        untouched = key.copy()
        with self.assertRaisesRegex(ValueError, "real-valued"):
            apply(np.zeros((1, 2)), key, np.ones((1, 1)), np.empty((2, 0)),
                  dtype=np.float64)
        np.testing.assert_array_equal(key, untouched)


if __name__ == "__main__":
    unittest.main()
