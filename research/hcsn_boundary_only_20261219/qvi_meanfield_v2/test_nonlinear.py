"""Meaningful regression, globalization, and failure-closed checks."""

import unittest

import numpy as np

from nonlinear import damped_newton


class NewtonTests(unittest.TestCase):
    def test_tiny_nonzero_initialization_does_not_limit_a_linear_step(self):
        jacobian = np.array([[.9826009480083113, 0., -3.036842378583095e-8, 0.],
                             [0., 1.0111908182411027, 0., -7.769978201868911e-10],
                             [0., 0., 1., 0.], [0., 0., 0., 1.]])
        target = np.array([3.459141297401686e-7, 5.885209707041112e-9, 0., 0.])
        initial = np.array([2.83274259514532e-15, 1.2458285693546412e-18, 0., 0.])
        feasible = lambda z: bool(np.isfinite(z).all() and np.min(z[:2]) >= -1e-11 and np.max(np.abs(z[2:])) <= .09)
        result = damped_newton(lambda z: (jacobian @ (z - target), jacobian), initial, feasible)
        self.assertTrue(result.success)
        np.testing.assert_allclose(result.x, target, rtol=0., atol=1e-20)
        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.records[0]["accepted_alpha"], 1.)

    def test_nonlinear_step_backtracks_inside_the_candidate_domain(self):
        result = damped_newton(lambda z: (np.array([z[0] ** 2 - 2]), np.array([[2 * z[0]]])),
                               np.array([.1]), lambda z: bool(0 <= z[0] <= 2))
        self.assertTrue(result.success)
        self.assertLess(abs(result.x[0] ** 2 - 2), 2e-13)
        attempts = [attempt for record in result.records for attempt in record["attempts"]]
        self.assertTrue(any(not attempt["domain_admitted"] for attempt in attempts))
        self.assertTrue(all(attempt["domain_admitted"] for attempt in attempts if attempt["accepted"]))

    def test_infeasible_root_is_not_accepted_or_residual_relaxed(self):
        result = damped_newton(lambda z: (z + 1, np.eye(1)), np.zeros(1), lambda z: bool(z[0] >= 0))
        self.assertFalse(result.success)
        self.assertEqual(result.message, "line_search_failed")
        np.testing.assert_array_equal(result.x, np.zeros(1))
        self.assertTrue(all(not attempt["accepted"] for record in result.records for attempt in record["attempts"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
