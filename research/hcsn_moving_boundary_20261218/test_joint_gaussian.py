"""Checks against reflection, hitting-time integration, and path intersection."""

import math
import unittest

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

from joint_gaussian import effective_diffusion, joint_first_passage


class JointGaussianTests(unittest.TestCase):
    def test_correlated_affine_boundary_matches_independent_time_density(self):
        x, horizon, rate, sa, sb = 0.2, 1.5, 0.7, 0.3, 0.2
        for rho in [-1.0, -0.4, 0.0, 0.9, 1.0]:
            variance = (sa - rho * sb) ** 2 + sb**2 * (1 - rho**2)
            drift = 0.04 - 0.03 - 0.05

            def density(t):
                return (
                    x
                    / math.sqrt(2 * math.pi * variance * t**3)
                    * math.exp(-((x + drift * t) ** 2) / (2 * variance * t))
                )

            expected = quad(density, 0, horizon, epsabs=2e-12, epsrel=2e-12)[0]
            discounted = quad(
                lambda t: math.exp(-rate * t) * density(t),
                0,
                horizon,
                epsabs=2e-12,
                epsrel=2e-12,
            )[0]
            observed = joint_first_passage(
                [0, horizon],
                [0.1, 0.1 + 0.05 * horizon],
                0.7,
                0.4,
                0.04,
                0.03,
                sa,
                sb,
                rho,
                discount=rate,
            )
            self.assertAlmostEqual(observed.hit_probability, expected, delta=2e-11)
            self.assertAlmostEqual(observed.discounted_hit, discounted, delta=2e-11)

    def test_common_noise_cancelled_path_keeps_first_contact_and_discount(self):
        result = joint_first_passage(
            [0, 0.5, 1.0, 2.0],
            [0, 0, 0.75, 0.25],
            0.5,
            0.0,
            0.1,
            0.1,
            0.3,
            0.3,
            1.0,
            discount=0.6,
        )
        self.assertEqual(
            (result.hit_probability, result.survival_probability), (1.0, 0.0)
        )
        self.assertAlmostEqual(
            result.discounted_hit, math.exp(-0.6 * 5 / 6), delta=1e-15
        )
        self.assertEqual(
            (result.unallocated_mass, result.endpoint_tail_bound), (0.0, 0.0)
        )

    def test_zero_diffusion_touch_rebound_initial_contact_and_survival(self):
        arguments = ([0, 1, 2], [0, 0.5, 0.125], 0.5, 0.0, 0.0, 0.0, 0.0, 0.0, -0.8)
        touching = joint_first_passage(*arguments, discount=0.7)
        self.assertEqual(touching.hit_probability, 1.0)
        self.assertAlmostEqual(touching.discounted_hit, math.exp(-0.7), delta=1e-15)
        initial = joint_first_passage(
            [0, 1], [0.5, 0], 0.5, 0, 0, 0, 0, 0, 0, discount=4
        )
        self.assertEqual((initial.hit_probability, initial.discounted_hit), (1.0, 1.0))
        surviving = joint_first_passage([0, 1], [0, 0.25], 0.5, 0, 0, 0, 0, 0, 0)
        self.assertEqual(
            (
                surviving.hit_probability,
                surviving.survival_probability,
                surviving.discounted_hit,
            ),
            (0.0, 1.0, 0.0),
        )

    def test_high_correlation_is_not_an_independent_boundary(self):
        sa, sb, x = 0.3, 0.2, 0.2
        correct = joint_first_passage([0, 1], [0, 0], x, 0, 0, 0, sa, sb, 0.9)
        wrong = joint_first_passage([0, 1], [0, 0], x, 0, 0, 0, sa, sb, 0.0)
        expected = 2 * ndtr(-x / math.sqrt(0.022))
        self.assertAlmostEqual(correct.hit_probability, expected, delta=2e-15)
        self.assertGreater(wrong.hit_probability - correct.hit_probability, 0.35)

    def test_invalid_covariance_and_unrepresentable_noise_are_explicit(self):
        for sa, sb, rho in [(0.3, 0.2, 1.01), (-0.3, 0.2, 0), (0.3, 0.2, np.nan)]:
            with self.assertRaises(ValueError):
                effective_diffusion(sa, sb, rho)
        with self.assertRaises(ArithmeticError):
            effective_diffusion(1e308, 1e308, -1)
        with self.assertRaises(ArithmeticError):
            effective_diffusion(
                np.nextafter(0.0, 1.0), np.nextafter(0.0, 1.0), np.nextafter(1.0, 0.0)
            )
        for times, path in [([0, 1, 1], [0, 0, 0]), ([0, 1], [0, np.nan])]:
            with self.assertRaises(ValueError):
                joint_first_passage(times, path, 0.2, 0, 0, 0, 0, 0, 0)


if __name__ == "__main__":
    unittest.main()
