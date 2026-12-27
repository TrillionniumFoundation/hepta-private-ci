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


if __name__ == "__main__":
    unittest.main()
