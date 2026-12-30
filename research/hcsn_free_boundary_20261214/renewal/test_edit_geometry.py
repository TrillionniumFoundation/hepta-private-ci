"""Independent linear-algebra examples for the bounded edit diagnostic."""

import math
import unittest

import numpy as np

from edit_geometry import exact_edit, ridge_edit, run_experiments


class EditGeometryTests(unittest.TestCase):
    def setUp(self):
        self.eye = np.eye(4)
        self.k0 = self.eye[:, :2]

    def test_minimum_norm_known_batch(self):
        keys = np.column_stack((self.eye[:, 2], self.eye[:, 3],
                                self.eye[:, 2] + self.eye[:, 3]))
        result = exact_edit(self.k0, keys, [[1., 2., 3.]])
        self.assertTrue(result["algebraically_feasible"])
        self.assertEqual(result["status"], "candidate")
        np.testing.assert_allclose(result["update"], [[0., 0., 1., 2.]], atol=1e-14)

    def test_every_nonzero_full_span_conflicts(self):
        for value in (1., 1e-12, 1e-100, 1e-300, np.nextafter(0., 1.)):
            result = exact_edit(self.eye, self.eye[:, :1], [[value]])
            self.assertFalse(result["algebraically_feasible"])
            self.assertEqual(result["status"], "incompatible")
            self.assertIsNone(result["update"])

    def test_zero_full_span_is_feasible(self):
        result = exact_edit(self.eye, self.eye[:, :1], [[0.]])
        self.assertTrue(result["algebraically_feasible"])
        self.assertEqual(result["update_norm"], 0.)

    def test_nonduplicate_protected_combination_conflicts(self):
        key = (self.eye[:, 0] + 2 * self.eye[:, 1])[:, None]
        self.assertFalse(exact_edit(self.k0, key, [[1e-300]])["algebraically_feasible"])

    def test_dependent_edit_tiny_conflict(self):
        keys = np.column_stack((self.eye[:, 2], 2 * self.eye[:, 2]))
        self.assertFalse(exact_edit(self.k0, keys, [[0., 1e-300]])["algebraically_feasible"])

    def test_tiny_attainable_change_is_not_erased(self):
        result = exact_edit(self.k0, self.eye[:, 2:3], [[1e-300]])
        self.assertTrue(result["algebraically_feasible"])
        self.assertEqual(result["update"][0][2], 1e-300)

    def test_representable_norms_survive_extreme_scaling(self):
        for value in (1e-300, np.nextafter(0., 1.), 1e300):
            result = exact_edit(self.k0, self.eye[:, 2:3], [[value]])
            self.assertEqual(result["status"], "candidate")
            self.assertEqual(result["update_norm"], value)

    def test_unrepresentable_ridge_objective_is_explicit(self):
        for value in (1e300, 1e-300):
            with self.assertRaises(FloatingPointError):
                ridge_edit([[1.]], [[1.]], [[value]])
        with self.assertRaises(FloatingPointError):
            ridge_edit(np.empty((1, 0)), [[1.]], [[np.nextafter(0., 1.)]],
                       preservation_weight=0.)

    def test_angle_amplification(self):
        for angle in (1e-2, 1e-4, 1e-6, 1e-8, 1e-10):
            key = (math.cos(angle) * self.eye[:, 0]
                   + math.sin(angle) * self.eye[:, 2])[:, None]
            result = exact_edit(self.k0, key, [[1.]])
            self.assertEqual(result["status"], "candidate")
            self.assertAlmostEqual(result["update_norm"] * math.sin(angle), 1., places=12)
            self.assertEqual(result["preserve_max_abs_error"], 0.)

    def test_near_rank_loss_is_feasible_but_unresolved(self):
        key = (self.eye[:, 0] + 1e-16 * self.eye[:, 2])[:, None]
        result = exact_edit(self.k0, key, [[1.]])
        self.assertTrue(result["algebraically_feasible"])
        self.assertEqual(result["status"], "numerically_unresolved_edit_space")

    def test_ridge_known_scalar_optimum(self):
        self.assertFalse(exact_edit([[1.]], [[1.]], [[1.]])["algebraically_feasible"])
        result = ridge_edit([[1.]], [[1.]], [[1.]], ridge=1., preservation_weight=2.)
        self.assertAlmostEqual(result["update"][0][0], .25, places=14)
        self.assertGreater(result["preserve_max_abs_error"], 0.)
        self.assertGreater(result["edit_max_abs_error"], 0.)

    def test_no_protected_keys(self):
        result = exact_edit(np.empty((4, 0)), self.eye[:, :1], [[2.]])
        np.testing.assert_allclose(result["update"], [[2., 0., 0., 0.]], atol=1e-14)

    def test_bad_inputs_rejected(self):
        for value in (float("nan"), float("inf"), 1j):
            with self.assertRaises(ValueError):
                exact_edit([[1.]], [[1.]], [[value]])
        with self.assertRaises(ValueError):
            exact_edit(np.eye(33), np.ones((33, 1)), [[1.]])
        with self.assertRaises(ValueError):
            ridge_edit([[1.]], [[1.]], [[1.]], ridge=0.)

    def test_experiment_retention_scope(self):
        result = run_experiments()["span_only_retention"]
        self.assertEqual(result["protected_error"], 0.)
        self.assertEqual(result["unprotected_key_output_change"], 1.)


if __name__ == "__main__":
    unittest.main()
