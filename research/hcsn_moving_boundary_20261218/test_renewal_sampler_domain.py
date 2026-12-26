"""Reject unsupported derived arithmetic while keeping legal escape draws."""

import unittest

import numpy as np

from renewal_event_sampler import simulate_renewal


class SamplerDomainTests(unittest.TestCase):
    def test_variance_underflow_and_overflow_rejected(self):
        for sigma in (1e-300, 1e300):
            with self.assertRaises(ArithmeticError):
                simulate_renewal(
                    [0, 1], [0, 0], 0.2, 0.15, 0.03, sigma, 0.2, paths=16, seed=1
                )

    def test_derived_rate_overflow_rejected(self):
        with self.assertRaises(ArithmeticError):
            simulate_renewal(
                [0, 1e-308], [0, 1e308], 0.2, 0.15, 0.03, 0.3, 0.2, paths=16, seed=1
            )

    def test_histogram_budget_rejected(self):
        with self.assertRaises(ArithmeticError):
            simulate_renewal(
                [0, 1], [0, 0], 0.2, 0.15, 0.03, 0.3, 1e-12, paths=16, seed=1
            )

    def test_gaussian_mean_overflow_rejected(self):
        with np.errstate(over="ignore", invalid="ignore"), self.assertRaises(ArithmeticError):
            simulate_renewal(
                [0, 1e210], [0, 0], 0.2, 0.15, 1e100, 0.3, 1e211, paths=16, seed=1
            )

    def test_legitimate_infinite_escape_time_is_allowed(self):
        result = simulate_renewal(
            [0, 1], [0, 0], 0.2, 0.15, 100.0, 0.1, 0.2, paths=64, seed=4
        )
        self.assertEqual(result["count_histogram"][0], 64)
        self.assertTrue(result["no_paths_discarded"])


if __name__ == "__main__":
    unittest.main()
