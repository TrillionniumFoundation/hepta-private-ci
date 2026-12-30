"""Independent objective, coordinate, storage and perturbation controls."""

import unittest
import numpy as np
from scipy.optimize import minimize

from .stable_transport import (IllConditionedReadoutError, StoredBudgetError,
                               solve_stable_readout, stable_transport_readout)


class StableTransportTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(20261230)
        self.h0 = self.rng.normal(size=(19, 4))
        self.h1 = self.h0 + .3 * self.rng.normal(size=(19, 4))
        self.w = self.rng.normal(size=(3, 4))

    def test_ridge_matches_independent_positive_definite_solve(self):
        result = stable_transport_readout(self.h0, self.h1, self.w, ridge=.13)
        residual = (self.h0 - self.h1) @ self.w.T
        residual -= residual.mean(axis=1, keepdims=True)
        expected = np.linalg.solve(self.h1.T @ self.h1 / 19 + .13 * np.eye(4),
                                   self.h1.T @ residual / 19)
        np.testing.assert_allclose(result.field, self.w + expected.T, atol=2e-14)
        self.assertLess(result.diagnostics['stored_kkt_stationarity_norm'], 1e-12)

    def test_budgeted_metric_solve_matches_independent_slsqp(self):
        h = self.h1
        r = (self.h0 - h) @ self.w.T
        r -= r.mean(axis=1, keepdims=True)
        mass = np.linspace(.1, 1, len(h)) / len(h)
        metric = np.diag([.4, 1., 2., 5.])
        ridge, radius = .17, .18
        def value(flat):
            d = flat.reshape(4, 3)
            e = h @ d - r
            e -= e.mean(axis=1, keepdims=True)
            return .5 * np.sum(mass[:, None] * e ** 2) + .5 * ridge * np.sum(d * (metric @ d))
        def gradient(flat):
            d = flat.reshape(4, 3)
            e = h @ d - r
            e -= e.mean(axis=1, keepdims=True)
            return (h.T @ (mass[:, None] * e) + ridge * metric @ d).ravel()
        constraint = {'type': 'ineq',
            'fun': lambda x: radius ** 2 - np.sum(x.reshape(4, 3) * (metric @ x.reshape(4, 3))),
            'jac': lambda x: (-2 * metric @ x.reshape(4, 3)).ravel()}
        oracle = minimize(value, np.zeros(12), jac=gradient, constraints=constraint,
                          method='SLSQP', options={'ftol': 1e-13, 'maxiter': 300})
        self.assertTrue(oracle.success, oracle.message)
        actual = stable_transport_readout(self.h0, h, self.w, ridge=ridge,
                                          radius=radius, row_weights=mass, feature_metric=metric)
        np.testing.assert_allclose((actual.field - self.w).T, oracle.x.reshape(4, 3), atol=4e-7)
        self.assertAlmostEqual(value((actual.field - self.w).T.ravel()), oracle.fun, places=11)
        self.assertLess(actual.diagnostics['stored_metric_update_norm'], radius + 1e-12)
        self.assertLess(abs(actual.diagnostics['primal_minus_dual_float64']), 1e-11)

    def test_general_coordinate_change_requires_transformed_metric(self):
        transform = np.diag([.2, .7, 2., 5.])
        transform[0, 2] = .3
        prior = np.linalg.solve(transform, self.w.T).T
        original = stable_transport_readout(self.h0, self.h1, self.w, ridge=.1, radius=.2)
        moved = stable_transport_readout(self.h0, self.h1 @ transform, self.w,
            proposed_field=prior, ridge=.1, radius=.2, feature_metric=transform.T @ transform)
        blind = stable_transport_readout(self.h0, self.h1 @ transform, self.w,
            proposed_field=prior, ridge=.1, radius=.2)
        np.testing.assert_allclose(moved.field @ transform.T, original.field, atol=1e-13)
        self.assertGreater(np.linalg.norm(blind.field @ transform.T - original.field), .01)

    def test_explicit_row_mass_and_replication_have_consistent_units(self):
        first = stable_transport_readout(self.h0, self.h1, self.w, ridge=.2, radius=.3)
        second = stable_transport_readout(np.repeat(self.h0, 2, axis=0),
            np.repeat(self.h1, 2, axis=0), self.w, ridge=.2, radius=.3)
        scaled = stable_transport_readout(self.h0, self.h1, self.w, ridge=.4,
            radius=.3, row_weights=np.full(19, 2 / 19))
        np.testing.assert_allclose(first.field, second.field, atol=2e-14)
        np.testing.assert_allclose(first.field, scaled.field, atol=2e-14)

    def test_zero_radius_and_stored_rounding_are_distinct(self):
        zero = stable_transport_readout(self.h0, self.h1, self.w, radius=0)
        np.testing.assert_array_equal(zero.field, self.w)
        self.assertIsNone(zero.diagnostics['trust_multiplier'])
        self.assertFalse(zero.field.flags.writeable)
        prior = np.array([[1.00000003, 0.], [-1.00000003, 0.]])
        for radius in (0, 1e-9):
            with self.assertRaises(StoredBudgetError):
                solve_stable_readout(np.eye(2), prior.T, prior,
                    radius=radius, storage_dtype='float32', budget_atol=0, budget_rtol=0)
        stored = solve_stable_readout(np.eye(2), prior.T, prior,
                                      radius=1e-3, storage_dtype='float32')
        self.assertGreater(stored.diagnostics['stored_metric_update_norm'], 0)
        self.assertFalse(stored.diagnostics['native_storage_dtype_replay'])

    def test_positive_ridge_keeps_a_small_nonzero_singular_direction(self):
        h = np.diag([1., 1e-18])
        target = np.array([[1., -1.], [1e10, -1e10]])
        solved = solve_stable_readout(h, target, np.zeros((2, 2)), ridge=.5)
        expected = np.array([[.5, 1e-8], [-.5, -1e-8]])
        np.testing.assert_allclose(solved.field, expected, rtol=2e-14, atol=1e-23)
        self.assertGreater(abs(solved.field[0, 1]), 0)

    def test_exact_zero_direction_uses_minimum_norm_representative(self):
        h = np.array([[1., 0., 0.], [0., 1., 0.], [1., 1., 0.]])
        target = np.array([[1., -1.], [2., -2.], [4., -4.]])
        result = solve_stable_readout(h, target, np.zeros((2, 3)))
        oracle = np.linalg.lstsq(h, target, rcond=None)[0].T
        np.testing.assert_allclose(result.field, oracle, atol=2e-14)
        np.testing.assert_array_equal(result.field[:, 2], [0, 0])

    def test_unresolved_duplicate_columns_refuse_undamped_blowup(self):
        h = np.array([[1., 1.], [2., 2.], [3., 3.]])
        target = np.array([[1., -1.], [0., 0.], [0., 0.]])
        with self.assertRaises(IllConditionedReadoutError):
            solve_stable_readout(h, target, np.zeros((2, 2)))
        ridge = solve_stable_readout(h, target, np.zeros((2, 2)), ridge=.1)
        expected = np.array([[1., 1.], [-1., -1.]]) / 28.3
        np.testing.assert_allclose(ridge.field, expected, atol=2e-15)
        bounded = solve_stable_readout(h, target, np.zeros((2, 2)), radius=.05)
        self.assertLessEqual(np.linalg.norm(bounded.field), .05 + 1e-14)
        self.assertLess(bounded.diagnostics['stored_kkt_stationarity_norm'], 1e-12)

    def test_fixed_design_label_perturbation_bound_with_active_radius(self):
        ridge, radius = .19, .12
        target = self.h0 @ self.w.T
        noise = .05 * self.rng.normal(size=target.shape)
        first = solve_stable_readout(self.h1, target, self.w, ridge=ridge, radius=radius)
        second = solve_stable_readout(self.h1, target + noise, self.w, ridge=ridge, radius=radius)
        noise -= noise.mean(axis=1, keepdims=True)
        bound = np.linalg.norm(noise) / np.sqrt(len(noise)) / (2 * np.sqrt(ridge))
        self.assertLessEqual(np.linalg.norm(second.field - first.field), bound + 1e-13)
        self.assertGreater(first.diagnostics['trust_multiplier'], 0)

    def test_changed_width_requires_explicit_prior(self):
        new_hidden = self.rng.normal(size=(19, 6))
        with self.assertRaises(ValueError):
            stable_transport_readout(self.h0, new_hidden, self.w, ridge=.1)
        prior = self.rng.normal(size=(3, 6))
        result = stable_transport_readout(self.h0, new_hidden, self.w,
                                          proposed_field=prior, ridge=.1)
        expected = solve_stable_readout(new_hidden, self.h0 @ self.w.T, prior, ridge=.1)
        np.testing.assert_array_equal(result.field, expected.field)

    def test_invalid_metric_mass_and_scalar_inputs_fail(self):
        for kwargs in ({'ridge': True}, {'radius': -1}, {'row_weights': np.zeros(19)},
                       {'row_weights': np.full(19, -1.)}, {'feature_metric': -np.eye(4)},
                       {'feature_metric': np.triu(np.ones((4, 4)))}, {'ridge': float('nan')}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                stable_transport_readout(self.h0, self.h1, self.w, **kwargs)


if __name__ == '__main__':
    unittest.main()
