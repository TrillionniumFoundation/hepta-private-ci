"""Physical shared-row oracles and representation-sensitive controls."""
import unittest
import numpy as np
from scipy.optimize import minimize
from .shared_scorer import solve_shared_scorer
from .stable_transport import StoredBudgetError


class SharedScorerTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(2026123007)
        self.h = self.rng.normal(size=(4, 7, 5))
        self.t = self.rng.normal(size=(4, 7))
        self.p = self.rng.normal(size=5)
        b = self.rng.normal(size=(5, 5))
        self.m = b.T @ b + np.eye(5)
        self.mass = np.array([0.1, 0.2, 0.3, 0.4])

    def test_ridge_matches_direct_scalar_normal_equation(self):
        f = (self.h - self.h.mean(1, keepdims=True)).reshape(-1, 5)
        t = (self.t - self.t.mean(1, keepdims=True)).ravel()
        q = np.repeat(self.mass / 7, 7)
        ridge = 0.17
        expected = self.p + np.linalg.solve(
            f.T @ (q[:, None] * f) + ridge * self.m, f.T @ (q * (t - f @ self.p)))
        solved = solve_shared_scorer(self.h, self.t, self.p, ridge=ridge,
                                     feature_metric=self.m, group_weights=self.mass)
        np.testing.assert_allclose(solved.weight, expected, atol=2e-13, rtol=2e-13)
        self.assertLess(solved.diagnostics['stored_stationarity_norm'], 1e-12)

    def test_group_gauge_and_feature_offsets_do_not_change_fit(self):
        solved = solve_shared_scorer(self.h, self.t, self.p, ridge=0.3)
        shifted = solve_shared_scorer(
            self.h + self.rng.normal(size=(4, 1, 5)) * 10,
            self.t + np.array([[20], [-30], [40], [5]]), self.p, ridge=0.3)
        np.testing.assert_allclose(shifted.weight, solved.weight, atol=2e-13, rtol=2e-13)
        wrong = solve_shared_scorer(self.h.reshape(1, 28, 5),
                                    (self.t + np.array([[20], [-30], [40], [5]])).reshape(1, 28),
                                    self.p, ridge=0.3)
        self.assertGreater(np.linalg.norm(wrong.weight - solved.weight), 0.1)

    def test_general_coordinate_metric_covariance(self):
        transform = np.diag([0.2, 1, 2, 4, 9.0])
        transform[1, 3] = 0.7
        original = solve_shared_scorer(self.h, self.t, self.p, ridge=0.1, radius=0.3,
                                       feature_metric=self.m)
        changed = solve_shared_scorer(self.h @ transform, self.t,
                                      np.linalg.solve(transform, self.p), ridge=0.1, radius=0.3,
                                      feature_metric=transform.T @ self.m @ transform)
        np.testing.assert_allclose(transform @ changed.weight, original.weight, atol=2e-12, rtol=2e-12)

    def test_group_replication_preserves_supplied_mass(self):
        original = solve_shared_scorer(self.h, self.t, self.p, ridge=0.4, group_weights=self.mass)
        duplicated = solve_shared_scorer(np.repeat(self.h, 2, axis=0), np.repeat(self.t, 2, axis=0),
                                         self.p, ridge=0.4, group_weights=np.repeat(self.mass / 2, 2))
        np.testing.assert_allclose(duplicated.weight, original.weight, atol=2e-13, rtol=2e-13)

    def test_final_physical_storage_and_zero_radius_are_checked(self):
        h, t = np.array([[[-1.0], [1.0]]]), np.array([[-1/3, 1/3]])
        with self.assertRaises(StoredBudgetError):
            solve_shared_scorer(h, t, np.zeros(1), radius=1/3, storage_dtype='float32',
                                budget_atol=0, budget_rtol=0)
        with self.assertRaises(StoredBudgetError):
            solve_shared_scorer(h, t, np.array([1/3]), radius=0, storage_dtype='float32')
        unchanged = solve_shared_scorer(h, t, np.array([0.25]), radius=0, storage_dtype='float32')
        np.testing.assert_array_equal(unchanged.weight, np.array([0.25], dtype=np.float32))
        self.assertFalse(unchanged.weight.flags.writeable)

    def test_active_physical_ball_matches_independent_slsqp(self):
        f = (self.h - self.h.mean(1, keepdims=True)).reshape(-1, 5)
        r = (self.t - self.t.mean(1, keepdims=True)).ravel() - f @ self.p
        q = np.repeat(self.mass / 7, 7)
        ridge, radius = 0.07, 0.2
        def objective(d):
            e = f @ d - r
            return 0.5 * (q @ e ** 2 + ridge * d @ self.m @ d)
        def jac(d):
            return f.T @ (q * (f @ d - r)) + ridge * self.m @ d
        oracle = minimize(objective, np.zeros(5), jac=jac, method='SLSQP',
                          constraints=[{'type': 'ineq', 'fun': lambda d: radius ** 2 - d @ self.m @ d,
                                        'jac': lambda d: -2 * self.m @ d}],
                          options={'ftol': 1e-13, 'maxiter': 200})
        self.assertTrue(oracle.success)
        solved = solve_shared_scorer(self.h, self.t, self.p, ridge=ridge, radius=radius,
                                     group_weights=self.mass, feature_metric=self.m)
        np.testing.assert_allclose(solved.weight - self.p, oracle.x, atol=2e-7, rtol=2e-7)
        self.assertAlmostEqual(solved.diagnostics['stored_metric_update_norm'], radius, places=12)
        self.assertLess(solved.diagnostics['stored_stationarity_norm'], 1e-12)
