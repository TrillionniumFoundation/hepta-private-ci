"""Independent analytic, quadrature, and numerical-optimization oracles."""

from fractions import Fraction
import math
import unittest

import numpy as np

from analytic_checks import initial_law_tilt, run_checks, solve_portfolio_qp


class AnalyticChecksTest(unittest.TestCase):
    def test_quadratic_oracle_correlation_and_hjb(self):
        report = run_checks()
        self.assertLess(report["portfolio_qp"]["max_objective_difference"], 1e-9)
        self.assertLess(report["portfolio_qp"]["max_kkt_residual"], 1e-8)
        self.assertGreater(report["covariance_counterexample"]["true_objective_gap"], 0.05)
        self.assertLess(report["gaussian_lq"]["max_hjb_residual"], 1e-6)
        self.assertLess(report["gaussian_lq"]["value_quadrature_error"], 1e-9)

    def test_cash_and_budget_boundaries_against_scalar_closed_form(self):
        for mu in (-2.0, 0.0, 0.1, 0.7, 5.0):
            gamma, variance = 1.3, 0.8
            solution = solve_portfolio_qp([mu], [[variance]], gamma)
            expected = min(1.0, max(0.0, mu / (gamma * variance)))
            self.assertAlmostEqual(solution.weights[0], expected, places=12)
            self.assertAlmostEqual(solution.cash, 1 - expected, places=12)
            self.assertLess(solution.kkt_residual, 1e-12)

    def test_initial_law_counterexample_against_exact_rational_arithmetic(self):
        result = initial_law_tilt(
            [0.5, 0.5], [[0.9, 0.1], [0.1, 0.9]], [math.log(9), 0]
        )
        p, initial, factor = [Fraction(9, 10), Fraction(1, 10)], Fraction(1, 2), 9
        h = [factor * good + 1 - good for good in p]
        exact_fixed = sum(initial * factor * good / normalizer
                          for good, normalizer in zip(p, h))
        normalizer = sum(initial * value for value in h)
        exact_global = sum(initial * factor * good for good in p) / normalizer
        self.assertAlmostEqual(result["fixed_initial_terminal"][0], float(exact_fixed))
        self.assertAlmostEqual(result["global_tilt_terminal"][0], float(exact_global))
        np.testing.assert_allclose(result["corrected_terminal"], result["global_tilt_terminal"],
                                   rtol=0, atol=1e-14)
        self.assertAlmostEqual(result["value_gap"], result["initial_kl"], places=13)

    def test_deterministic_initial_law_and_constant_h_remove_bias(self):
        for initial, transitions in (
            ([1, 0], [[0.9, 0.1], [0.1, 0.9]]),
            ([0.3, 0.7], [[0.4, 0.6], [0.4, 0.6]]),
        ):
            result = initial_law_tilt(initial, transitions, [math.log(9), 0])
            np.testing.assert_allclose(result["fixed_initial_terminal"],
                                       result["global_tilt_terminal"], atol=1e-14)
            self.assertAlmostEqual(result["value_gap"], 0, places=13)

    def test_reward_offset_invariance_and_large_reward_numerics(self):
        base = initial_law_tilt([0.2, 0.8], [[0.8, 0.2], [0.1, 0.9]], [1, -2], 0.7)
        shifted = initial_law_tilt([0.2, 0.8], [[0.8, 0.2], [0.1, 0.9]], [1001, 998], 0.7)
        for name in ("fixed_initial_terminal", "global_tilt_terminal", "corrected_initial"):
            np.testing.assert_allclose(base[name], shifted[name], rtol=0, atol=1e-12)
        self.assertAlmostEqual(shifted["global_value"] - base["global_value"], 1000)

    def test_invalid_covariance_does_not_claim_concave_optimality(self):
        for covariance in ([[1, 2], [2, 1]], [[1, 1], [1, 1]], [[1, 0.5], [0.2, 1]]):
            with self.assertRaises(ValueError):
                solve_portfolio_qp([0.5, 0.7], covariance)


if __name__ == "__main__":
    unittest.main()
