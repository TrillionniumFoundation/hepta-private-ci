"""Regression checks for scores when the first stage becomes deterministic."""

import math
import unittest

import numpy as np

from two_stage_closed import closed_event, quad_checks, reference_mp, stress_cases


class TwoStageClosedScoreTests(unittest.TestCase):
    def assert_reference_score(self, theta, times, sigmas, score_tolerance=2e-10):
        observed_value, observed_score = closed_event(theta, times, sigmas)
        expected_value, expected_score = reference_mp(theta, times, sigmas)
        self.assertLessEqual(abs(observed_value - expected_value), 2e-8)
        scaled_error = abs(observed_score - expected_score) / np.maximum(
            1.0, abs(expected_score)
        )
        self.assertLessEqual(float(np.max(scaled_error)), score_tolerance)

    def test_short_first_interval_scores_match_reflected_density(self):
        for duration in (1e-4, 1e-8, 1e-12, 1e-14, 1e-16, 1e-20):
            for first_drift, second_drift in ((-.3, .5), (1.2, -.8), (-1.2, .8)):
                with self.subTest(duration=duration, drifts=(first_drift, second_drift)):
                    self.assert_reference_score(
                        [.8, first_drift, second_drift], [duration, .8], [.8, 1.1]
                    )

    def test_low_first_stage_noise_scores_match_reflected_density(self):
        for first_noise in (1e-2, 1e-4, 1e-6, 1e-8, 1e-10):
            for first_drift in (-.3, .3):
                with self.subTest(noise=first_noise, first_drift=first_drift):
                    self.assert_reference_score(
                        [.8, first_drift, .5], [.35, .8], [first_noise, 1.1]
                    )

    def test_low_noise_near_wall_preserves_unresolved_argument_offsets(self):
        for margin in (1e-14, 1e-20, 1e-30):
            for first_noise in (1e-4, 1e-6, 1e-8, 1e-10):
                for first_drift in (.3, 1.2):
                    with self.subTest(
                        margin=margin, noise=first_noise, first_drift=first_drift
                    ):
                        self.assert_reference_score(
                            [margin, first_drift, .5], [.35, .8], [first_noise, 1.1]
                        )
        v1, v2 = 1e-16 * .35, 1.1**2 * .8
        total = v1 + v2
        scale = math.sqrt(v1 * v2 / total)
        cu = (v2 / total) / scale
        for first_drift in (.3, 1.2):
            center = ((v2 / total) * first_drift * .35 - (v1 / total) * .5 * .8) / scale
            boundary = 1e-3 / (cu * (1 + abs(center)))
            for side in (.999999, 1.000001):
                with self.subTest(boundary_side=side, first_drift=first_drift):
                    self.assert_reference_score(
                        [boundary * side, first_drift, .5], [.35, .8], [1e-8, 1.1]
                    )

    def test_zero_first_interval_limit_has_single_stage_score(self):
        margin, drift, duration, sigma = .8, .5, .8, 1.1
        value, score = closed_event([margin, -.3, drift], [1e-16, duration], [.8, sigma])
        displacement = margin + drift * duration
        expected_value = (
            math.log(margin)
            - displacement**2 / (2 * sigma**2 * duration)
            - math.log(sigma * math.sqrt(2 * math.pi) * duration**1.5)
        )
        expected_score = [
            1 / margin - displacement / (sigma**2 * duration),
            0.0,
            -displacement / sigma**2,
        ]
        self.assertLessEqual(abs(value - expected_value), 2e-13)
        np.testing.assert_allclose(score, expected_score, rtol=2e-12, atol=2e-13)

    def test_original_density_score_and_positive_kernel_checks(self):
        stress_cases()
        quad_checks()

    def test_seeded_wide_scale_scores_match_reflected_density(self):
        rng = np.random.default_rng(20261202084)
        for case in range(200):
            margin = float(10 ** rng.uniform(-12, 1))
            times = list(map(float, 10 ** rng.uniform(-6, 1, 2)))
            sigmas = list(map(float, 10 ** rng.uniform(-2, 1, 2)))
            theta = [margin, *map(float, rng.uniform(-10, 10, 2))]
            with self.subTest(case=case):
                self.assert_reference_score(theta, times, sigmas, score_tolerance=2e-8)


if __name__ == "__main__":
    unittest.main()
