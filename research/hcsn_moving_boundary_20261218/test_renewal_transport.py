"""Development tests: independent laws, cohort indexing, and calendar reset."""

import unittest

import numpy as np

from moving_boundary import hit_and_survival
from renewal_event_sampler import simulate_renewal
from renewal_transport import (
    affine_count_moments,
    affine_hit_density,
    renewal_transport,
)


class RenewalTransportTests(unittest.TestCase):
    def test_flux_is_cdf_time_derivative(self):
        for drift in (-0.2, 0.0, 0.17):
            for duration in (0.15, 0.7, 1.4):
                epsilon = 1e-5 * duration
                derivative = (
                    hit_and_survival(0.21, drift, 0.3, duration + epsilon)[0]
                    - hit_and_survival(0.21, drift, 0.3, duration - epsilon)[0]
                ) / (2 * epsilon)
                self.assertAlmostEqual(
                    float(affine_hit_density(0.21, drift, 0.3, duration)),
                    float(derivative),
                    delta=2e-9,
                )

    def test_constant_cohorts_and_renewal_reference(self):
        times = np.linspace(0, 0.8, 65)
        result = renewal_transport(
            times, np.zeros_like(times), 0.2, 0.15, 0.03, 0.28, 0.2
        )
        flux = affine_hit_density(0.2, 0.03, 0.28, times[1:])
        np.testing.assert_allclose(
            result["initial_first_hit_density"][1:], flux, rtol=3e-10, atol=2e-11
        )
        for start in (0, 5, 31):
            reference = affine_hit_density(
                0.15, 0.03, 0.28, times[start + 1 :] - times[start]
            )
            np.testing.assert_allclose(
                result["reset_first_hit_density"][start, start + 1 :],
                reference,
                rtol=3e-10,
                atol=2e-11,
            )
        expected = affine_count_moments(0.2, 0.15, 0.03, 0.28, 0.8, 0.2)
        self.assertAlmostEqual(result["mean_count"], expected["mean_count"], delta=3e-5)
        self.assertLess(abs(result["mass_residual"]), 2e-5)
        self.assertGreaterEqual(float(np.min(result["event_intensity"])), 0)

    def test_translation_and_no_release_within_horizon(self):
        times = np.linspace(0, 0.8, 65)
        boundary = np.interp(times, [0, 0.4, 0.8], [0, 0.05, -0.01])
        first = renewal_transport(times, boundary, 0.2, 0.15, 0.03, 0.28, 1.0)
        shifted = renewal_transport(times, boundary + 2.0, 0.2, 0.15, 0.03, 0.28, 1.0)
        np.testing.assert_allclose(
            first["event_intensity"], shifted["event_intensity"], rtol=2e-12, atol=2e-12
        )
        np.testing.assert_array_equal(
            first["event_intensity"], first["initial_first_hit_density"]
        )
        self.assertEqual(first["pathwise_event_bound"], 1)
        self.assertEqual(
            first["count_from_renewal_cdf"], first["initial_first_hit_probability"][-1]
        )

    def test_event_sampler_against_constant_renewal_moments(self):
        for drift, seed in ((-0.12, 3101), (0.08, 3102), (0.0, 3103), (1e-15, 3104)):
            exact = affine_count_moments(0.2, 0.15, drift, 0.28, 1.3, 0.2)
            sample = simulate_renewal(
                [0, 0.3, 0.8, 1.3],
                [0, 0, 0, 0],
                0.2,
                0.15,
                drift,
                0.28,
                0.2,
                paths=32768,
                seed=seed,
            )
            bound = 5 * np.sqrt(exact["variance"] / sample["paths"])
            self.assertLess(abs(sample["mean_count"] - exact["mean_count"]), bound)
            self.assertEqual(sum(sample["count_histogram"]), sample["paths"])
            self.assertTrue(sample["no_paths_discarded"])

    def test_profile_rejects_nonuniform_grid_and_fractional_delay(self):
        with self.assertRaises(ValueError):
            renewal_transport([0, 0.1, 0.3], [0, 0, 0], 0.2, 0.15, 0, 0.3, 0.1)
        with self.assertRaises(ValueError):
            renewal_transport([0, 0.1, 0.2], [0, 0, 0], 0.2, 0.15, 0, 0.3, 0.15)


if __name__ == "__main__":
    unittest.main()
