"""Independent local asymptotics, exact sqrt error and guarded cusp counts."""

import math
import unittest

import numpy as np
from scipy.integrate import quad

from cusp import renewal_cusp, sqrt_trapezoid_errors
from moving_boundary import first_passage

MACRO_TIMES = np.array([0.0, 0.25, 0.6, 1.1, 1.6])
HUMP = np.array([0.0, 0.045, 0.085, 0.02, -0.025])


def two_phase_flux(h, before, after, *, initial=0.17, sigma=0.31, knot=0.4):
    """Independent adaptive spatial integral; no transport/cohort code calls."""
    scale = sigma * math.sqrt(h)
    variance = sigma * sigma * knot
    prefactor = sigma / math.sqrt(2 * math.pi * h)

    def integrand(z):
        y = scale * z
        old_density = math.exp(
            -((y - initial - before * knot) ** 2) / (2 * variance)
        ) / math.sqrt(2 * math.pi * variance)
        old_density *= -math.expm1(-2 * initial * y / variance)
        return (
            prefactor
            * z
            * math.exp(-0.5 * (z + after * math.sqrt(h) / sigma) ** 2)
            * old_density
        )

    return quad(integrand, 0.0, np.inf, epsabs=1e-12, epsrel=1e-12, limit=200)


def old_flux(before, *, initial=0.17, sigma=0.31, knot=0.4):
    return (
        initial
        / (sigma * math.sqrt(2 * math.pi * knot**3))
        * math.exp(-((initial + before * knot) ** 2) / (2 * sigma * sigma * knot))
    )


class CuspTests(unittest.TestCase):
    def test_sqrt_error_matches_exact_integral_and_bound(self):
        dt = 0.03125
        errors = sqrt_trapezoid_errors(64, dt)
        self.assertEqual(errors[0], 0)
        self.assertTrue(np.all(np.diff(errors) > 0))
        self.assertLess(errors[-1], dt**1.5 / 4)
        for steps in [1, 2, 7, 32, 64]:
            times = np.arange(steps + 1) * dt
            independent = 2 * times[-1] ** 1.5 / 3 - np.trapezoid(np.sqrt(times), times)
            self.assertAlmostEqual(errors[steps], independent, delta=2e-15)

    def test_independent_local_flux_has_predicted_signed_sqrt_coefficient(self):
        for before, after in [(-0.12, 0.16), (0.15, -0.11)]:
            expected = 2 * math.sqrt(2 / math.pi) * (before - after) / 0.31
            residuals = []
            for h in [1e-3, 1e-4, 1e-5, 1e-6]:
                value, error = two_phase_flux(h, before, after)
                observed = (value / old_flux(before) - 1) / math.sqrt(h)
                residuals.append(abs(observed - expected))
                self.assertLess(error, 1e-10)
            self.assertLess(residuals[-1], residuals[0])
            self.assertLess(residuals[-1], 0.005 * (1 + abs(expected)))

    def test_flat_path_reduces_to_parent_intensity_and_count(self):
        times = np.linspace(0, 1.6, 33)
        result = renewal_cusp(
            times, np.zeros_like(times), 0.17, 0.13, 0.03, 0.31, 0.2, nodes=192
        )
        np.testing.assert_array_equal(
            result["diagnostics"]["beta"], np.zeros_like(times)
        )
        np.testing.assert_allclose(
            result["event_intensity"],
            result["uncorrected_event_intensity"],
            atol=2e-13,
            rtol=0,
        )
        self.assertAlmostEqual(
            result["mean_count"], result["uncorrected_mean_count"], delta=2e-13
        )

    def test_no_reset_count_improves_against_independent_macro_cdf(self):
        times = np.linspace(0, 1.6, 65)
        boundary = np.interp(times, MACRO_TIMES, HUMP)
        result = renewal_cusp(times, boundary, 0.17, 0.13, 0.03, 0.31, 1.6, nodes=256)
        reference = first_passage(
            MACRO_TIMES, HUMP, 0.17, 0.03, 0.31, nodes=384, cutoff=4
        ).hit_probability
        corrected_error = abs(result["mean_count"] - reference)
        baseline_error = abs(result["uncorrected_mean_count"] - reference)
        self.assertLess(corrected_error, 0.5 * baseline_error)
        self.assertLess(corrected_error, 2e-4)

    def test_negative_count_weights_rejected_even_without_reinjection(self):
        with self.assertRaisesRegex(ArithmeticError, "negative cusp-corrected"):
            renewal_cusp(
                [0, 0.25, 0.5], [0, 0.3, -0.3], 0.17, 0.13, 0, 0.1, 1.0, nodes=192
            )

    def test_sufficient_weight_condition_is_not_treated_as_necessary(self):
        dt, sigma = 0.25, 0.3
        after = 4.5 * sigma / (math.sqrt(dt) * 2 * math.sqrt(2 / math.pi))
        result = renewal_cusp(
            [0, dt, 2 * dt], [0, 0, -after * dt], 0.17, 0.13, 0, sigma, dt, nodes=192
        )
        self.assertFalse(result["diagnostics"]["sufficient_positive_weight_condition"])
        self.assertGreater(result["diagnostics"]["minimum_count_weight"], 0)
        self.assertGreater(result["diagnostics"]["minimum_reinjection_weight"], 0)
        self.assertGreater(result["mean_count"], 0)

    def test_translation_and_fixed_grid_domain(self):
        times = np.linspace(0, 1.6, 33)
        boundary = np.interp(times, MACRO_TIMES, HUMP)
        original = renewal_cusp(times, boundary, 0.17, 0.13, 0.03, 0.31, 0.2, nodes=192)
        shifted = renewal_cusp(
            times, boundary + 0.3, 0.17, 0.13, 0.03, 0.31, 0.2, nodes=192
        )
        np.testing.assert_allclose(
            original["event_intensity"], shifted["event_intensity"], atol=2e-13, rtol=0
        )
        with self.assertRaisesRegex(ValueError, "uniform"):
            renewal_cusp([0, 0.3, 0.5], [0, 0, 0], 0.17, 0.13, 0.03, 0.31, 0.2)
        with self.assertRaisesRegex(ValueError, "integer"):
            renewal_cusp([0, 0.25, 0.5], [0, 0, 0], 0.17, 0.13, 0.03, 0.31, 0.2)


if __name__ == "__main__":
    unittest.main()
