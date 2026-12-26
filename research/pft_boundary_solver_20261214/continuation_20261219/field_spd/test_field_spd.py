"""Independent dense, rank, and Bellman checks for the numeric bridge."""

import unittest

import numpy as np

from field_spd import NumericalRejection, field_actions, riccati_design


class FieldControlTests(unittest.TestCase):
    def test_dense_reference_and_owner_partitions(self):
        rng = np.random.default_rng(20261219)
        for r, m in [(1, 7), (2, 11), (5, 17)]:
            for prank in [0, 1, r]:
                for a in [0.2, 1.0, 3.0]:
                    with self.subTest(r=r, m=m, rank=prank, effort=a):
                        factor = rng.normal(size=(r, prank))
                        p = factor @ factor.T
                        d = rng.normal(size=(r, m))
                        q = rng.normal(size=(r, 4))
                        dense = -np.linalg.solve(a * np.eye(m) + d.T @ p @ d, d.T @ q)
                        for owners in [1, 2, 4]:
                            parts, info = field_actions(np.array_split(d, owners, axis=1), p, q, a)
                            actual = np.vstack(parts)
                            np.testing.assert_allclose(actual, dense, rtol=1e-9, atol=1e-10)
                            self.assertTrue(info["accepted"])
                            error = np.linalg.norm(actual - dense, axis=0)
                            bound = np.array(info["action_error_bound_per_rhs"])
                            self.assertTrue(np.all(error <= bound + 1e-10))

    def test_singular_curvature_with_affine_term_outside_its_range(self):
        p = np.diag([1.0, 0.0])
        d = np.array([[1., 0., 1.], [0., 1., 1.]])
        q = np.array([[0.], [3.]])
        actual, info = field_actions([d], p, q, 0.5)
        dense = -np.linalg.solve(0.5 * np.eye(3) + d.T @ p @ d, d.T @ q)
        np.testing.assert_allclose(actual[0], dense, atol=1e-12)
        self.assertGreater(np.linalg.norm(actual[0]), 1)
        self.assertEqual(info["retained_rank"], 2)

    def test_rank_deficiency_and_zero_action_map(self):
        d = np.array([[1., 2., 3.], [2., 4., 6.]])
        p = np.array([[2., .1], [.1, 1.]])
        q = np.eye(2)
        actual, info = field_actions([d], p, q, 1.)
        dense = -np.linalg.solve(np.eye(3) + d.T @ p @ d, d.T @ q)
        np.testing.assert_allclose(actual[0], dense, atol=1e-12)
        self.assertEqual(info["retained_rank"], 1)
        zero, zero_info = field_actions([np.zeros((2, 3))], p, q, 1.)
        np.testing.assert_array_equal(zero[0], np.zeros((3, 2)))
        self.assertEqual(zero_info["retained_rank"], 0)

    def test_rank_truncation_cannot_hide_required_direction(self):
        with self.assertRaises(NumericalRejection) as caught:
            field_actions([np.diag([1., 1e-8])], np.eye(2), np.array([[0.], [1.]]), 1e-16)
        self.assertFalse(caught.exception.diagnostics["accepted"])
        self.assertEqual(caught.exception.diagnostics["retained_rank"], 1)

    def test_small_relative_residual_can_still_have_large_action_error(self):
        # First RHS gradient dominates, but the discarded direction has a huge
        # optimum under tiny effort. Both checks must be required.
        with self.assertRaises(NumericalRejection) as caught:
            field_actions([np.diag([1., 1e-8])], np.zeros((2, 2)),
                          np.array([[1.], [1e-2]]), 1e-16,
                          relative_tolerance=1e-9, relative_action_tolerance=1e-12)
        info = caught.exception.diagnostics
        self.assertLess(info["relative_gradient_per_rhs"][0], 1e-9)
        self.assertGreater(info["relative_action_error_bound_per_rhs"][0], 1e-12)

    def test_nonsymmetric_field_matrix_is_not_a_cholesky_input(self):
        p = np.array([[4., 3.], [3., 4.]])
        d = np.diag([10., 1.])
        a = 0.3
        field_matrix = a * np.eye(2) + p @ d @ d.T
        self.assertGreater(np.linalg.norm(field_matrix - field_matrix.T), 100)
        with self.assertRaises(np.linalg.LinAlgError):
            np.linalg.cholesky(field_matrix)
        actual, _ = field_actions([d], p, np.eye(2), a)
        expected = -d.T @ np.linalg.solve(field_matrix, np.eye(2))
        np.testing.assert_allclose(actual[0], expected, atol=1e-12)

    def test_full_bellman_value_includes_drift_and_noise(self):
        rng = np.random.default_rng(71)
        n, r, m, h, lam = 3, 2, 7, .03, .7
        fs = np.eye(r)[None] + .1 * rng.normal(size=(n, r, r))
        ds = .1 * rng.normal(size=(n, r, m))
        drifts = .1 * rng.normal(size=(n, r))
        cov = np.repeat((.02 * np.eye(r))[None], n, axis=0)
        target = np.array([.3, -.2])
        result = riccati_design(fs, [[d] for d in ds], cov, h, lam, target, drifts)
        for k in range(n):
            p, ell = result["P"][k + 1], result["ell"][k + 1]
            for y in rng.normal(size=(4, r)):
                u = -result["K"][k] @ y + result["v"][k]
                dense = -np.linalg.solve(h * lam * np.eye(m) + ds[k].T @ p @ ds[k],
                                         ds[k].T @ (p @ (fs[k] @ y + drifts[k]) + ell))
                np.testing.assert_allclose(u, dense, atol=1e-12)
                mean = fs[k] @ y + drifts[k] + ds[k] @ u
                bellman = (h * (np.sum((y - target) ** 2) + lam * (u @ u)) / 2
                           + mean @ p @ mean / 2 + ell @ mean
                           + result["constant"][k + 1] + np.trace(p @ cov[k]) / 2)
                polynomial = (y @ result["P"][k] @ y / 2
                              + result["ell"][k] @ y + result["constant"][k])
                self.assertAlmostEqual(bellman, polynomial, places=12)

    def test_invalid_curvature_rejected(self):
        for p in [np.diag([1., -.1]), np.array([[1., .2], [0., 1.]])]:
            with self.assertRaises(NumericalRejection):
                field_actions([np.eye(2)], p, np.eye(2), 1.)

    def test_nonfinite_backward_value_is_not_returned(self):
        with np.errstate(over="ignore", invalid="ignore"):
            for transition, target in [(0., 1e308), (1e155, 0.)]:
                with self.assertRaises(NumericalRejection):
                    riccati_design(np.array([[[transition]]]), [[np.zeros((1, 1))]],
                                    np.zeros((1, 1, 1)), 1., 1., np.array([target]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
