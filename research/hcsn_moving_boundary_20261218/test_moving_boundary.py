"""Scientific checks against independent analytic/integral identities."""

import unittest

import numpy as np
from scipy.integrate import quad

from moving_boundary import (
    affine_envelope,
    curvature_envelopes,
    discounted_hit,
    first_passage,
    hit_and_survival,
    killed_kernel,
)


class MovingBoundaryTests(unittest.TestCase):
    def test_tiny_diffusion_discounted_hit_has_correct_deterministic_limit(self):
        for sigma in [1e-6, 1e-8]:
            value = discounted_hit(0.1, -0.5, sigma, 1.0, 0.08)
            self.assertAlmostEqual(float(value), np.exp(-0.08 * 0.2), delta=2e-12)
        contact = first_passage([0, 1], [0, 0], 0.2, -0.2, 1e-10, discount=0.7)
        self.assertAlmostEqual(contact.hit_probability, 0.5, delta=3e-10)
        self.assertAlmostEqual(contact.discounted_hit, 0.5 * np.exp(-0.7), delta=3e-10)

    def test_contact_discount_keeps_sub_ulp_root_correction(self):
        # Independent 120-digit inverse-Gaussian formula, rounded once here.
        for sigma, expected in [
            (1e-7, 0.248292770761044070296538517376),
            (1e-9, 0.248292653084357999923491276115),
            (1e-10, 0.248292652014570081472637846339),
        ]:
            observed = discounted_hit(0.2, -0.2, sigma, 1.0, 0.7)
            self.assertAlmostEqual(float(observed), expected, delta=2e-16)
        for sigma in [1e-100, 1e-200]:
            with self.assertRaisesRegex(ArithmeticError, "binary64 arithmetic domain"):
                first_passage([0, 1], [0, 0], 0.2, -0.2, sigma, discount=0.7)

    def test_underresolved_gaussian_cannot_silently_disappear(self):
        for sigma in [0.1, 0.01]:
            with self.assertRaises(ArithmeticError):
                first_passage([0, 0.5, 1], [0, 0, 0], 0.5, 0, sigma, nodes=16, cutoff=3)

    def test_killed_mass_and_discounted_first_hit_time_density(self):
        for x, drift, sigma, horizon in [
            (0.3, -0.1, 0.2, 2.0),
            (0.06, 0.4, 0.3, 0.5),
            (1.0, -0.8, 0.5, 0.8),
            (0.2, 0.0, 0.1, 4.0),
        ]:
            hit, survival = hit_and_survival(x, drift, sigma, horizon)

            def time_density(t):
                return (
                    x
                    / (sigma * np.sqrt(2 * np.pi * t**3))
                    * np.exp(-((x + drift * t) ** 2) / (2 * sigma**2 * t))
                )

            hit_integral = quad(time_density, 0, horizon, epsabs=2e-12, epsrel=2e-12)[0]
            discounted = quad(
                lambda t: np.exp(-0.7 * t) * time_density(t),
                0,
                horizon,
                epsabs=2e-12,
                epsrel=2e-12,
            )[0]
            mass = quad(
                lambda y: killed_kernel(x, y, drift, sigma, horizon),
                0,
                np.inf,
                epsabs=2e-12,
                epsrel=2e-12,
            )[0]
            self.assertAlmostEqual(float(hit), hit_integral, delta=2e-11)
            self.assertAlmostEqual(float(survival), mass, delta=2e-11)
            self.assertAlmostEqual(
                float(discounted_hit(x, drift, sigma, horizon, 0.7)),
                discounted,
                delta=2e-11,
            )
            self.assertAlmostEqual(float(hit + survival), 1, delta=2e-14)

    def test_polygon_semigroup_reproduces_affine_closed_form(self):
        for slope in [-0.2, 0.0, 0.3]:
            for steps in [2, 8, 24]:
                times = np.linspace(0, 2, steps + 1)
                boundary = 0.17 + slope * times
                exact, _ = hit_and_survival(0.21, 0.04 - slope, 0.3, 2.0)
                exact_g = discounted_hit(0.21, 0.04 - slope, 0.3, 2.0, 0.7)
                result = first_passage(
                    times, boundary, 0.38, 0.04, 0.3, discount=0.7, nodes=256, cutoff=4
                )
                self.assertAlmostEqual(
                    result.hit_probability, float(exact), delta=2e-10
                )
                self.assertAlmostEqual(
                    result.discounted_hit, float(exact_g), delta=2e-10
                )

    def test_order_and_absolute_translation(self):
        times = np.linspace(0, 1.8, 17)
        path = 0.04 * np.sin(4 * times) + 0.06 * times
        kwargs = dict(drift=0.03, sigma=0.25, nodes=256, cutoff=3)
        base = first_passage(times, path, 0.2, **kwargs)
        higher = first_passage(times, path + 0.03, 0.2, **kwargs)
        translated = first_passage(times, path + 5, 5.2, **kwargs)
        self.assertGreater(higher.hit_probability, base.hit_probability)
        self.assertAlmostEqual(
            base.hit_probability, translated.hit_probability, delta=2e-13
        )
        lower, upper = affine_envelope(times, path, 0.2, 0.03, 0.25)
        self.assertLessEqual(lower, base.hit_probability)
        self.assertGreaterEqual(upper, base.hit_probability)

    def test_curvature_envelope_changes_initial_distance(self):
        times = np.linspace(0, 2, 9)
        path = 0.07 * np.sin(3 * times)
        low, high, epsilon = curvature_envelopes(times, path, 0.07 * 3**2)
        fine = np.linspace(0, 2, 1001)
        true = 0.07 * np.sin(3 * fine)
        self.assertTrue(np.all(np.interp(fine, times, low) <= true + 1e-15))
        self.assertTrue(np.all(np.interp(fine, times, high) >= true - 1e-15))
        self.assertAlmostEqual(epsilon, 0.07 * 9 * (2 / 8) ** 2 / 8)
        stopped_upper = first_passage(times, high, epsilon / 2, 0.0, 0.2)
        self.assertEqual(stopped_upper.hit_probability, 1.0)

    def test_truncated_mass_brackets_and_gaussian_tail_direction(self):
        times = np.array([0.0, 0.6, 1.2])
        path = np.array([0.0, 0.06, -0.03])
        small = first_passage(times, path, 0.2, 0.08, 0.3, nodes=256, cutoff=0.7)
        large = first_passage(times, path, 0.2, 0.08, 0.3, nodes=384, cutoff=4)
        self.assertLessEqual(small.hit_probability, large.hit_probability + 1e-13)
        self.assertGreaterEqual(
            1 - small.survival_probability + 1e-13, large.hit_probability
        )
        self.assertLessEqual(small.unallocated_mass, small.endpoint_tail_bound + 1e-13)

    def test_no_invented_probability_for_invalid_paths(self):
        for times, path, sigma in [
            ([0, 1, 1], [0, 0, 0], 0.2),
            ([0, 1], [0, np.nan], 0.2),
            ([0, 1], [0, 0], 0),
        ]:
            with self.assertRaises(ValueError):
                first_passage(times, path, 0.2, 0.0, sigma)
        with self.assertRaises(ValueError):
            curvature_envelopes([0, 1], [0, 0], -1)


if __name__ == "__main__":
    unittest.main()
