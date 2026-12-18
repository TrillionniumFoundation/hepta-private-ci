"""Small independent-density, derivative, covariance and rejection checks."""

import math
import unittest

import mpmath as mp
import numpy as np
from inverse import (
    inverse_jacobian,
    inverse_parameters,
    log_probability_jacobian,
    observation_moments,
)
from scipy.integrate import quad


def density_moment(q, *, x=0.2, a=0.0, sigma=0.3):
    def integrand(t):
        if t == 0:
            return 0.0
        return (
            x
            / (sigma * math.sqrt(2 * math.pi * t**3))
            * math.exp(-((x + a * t) ** 2) / (2 * sigma**2 * t) - q * t)
        )

    return quad(integrand, 0, np.inf, epsabs=3e-13, epsrel=3e-13)[0]


def finite_difference(first, second, options):
    q1, q2 = options["discount1"], options["discount2"]
    steps = 1e-4 * np.array(
        [
            min(first - second, 1 - first, second ** (q1 / q2) - first),
            min(second, first - second, second - first ** (q2 / q1)),
        ]
    )
    columns = []
    for index, step in enumerate(steps):
        shift = np.zeros(2)
        shift[index] = step
        values = [
            inverse_parameters(*(np.array([first, second]) + k * shift), **options)
            for k in (-2, -1, 1, 2)
        ]
        columns.append(
            (values[0] - 8 * values[1] + 8 * values[2] - values[3]) / (12 * step)
        )
    return np.stack(columns, axis=-1)


class TwoDiscountTests(unittest.TestCase):
    def test_signed_and_zero_drifts_from_independent_density(self):
        for a in (-0.2, 0.0, 0.2):
            first, second = [density_moment(q, a=a) for q in (0.25, 1.0)]
            observed = inverse_parameters(
                first, second, distance=0.2, discount1=0.25, discount2=1.0
            )
            np.testing.assert_allclose(observed, [a, 0.3], atol=2e-12, rtol=2e-11)

    def test_analytic_jacobian_against_five_point_differences(self):
        options = {"distance": 0.2, "discount1": 0.25, "discount2": 1.0}
        for a in (-0.2, 0.0, 0.2):
            probabilities = [density_moment(q, a=a) for q in (0.25, 1.0)]
            analytic = inverse_jacobian(*probabilities, **options)
            numerical = finite_difference(*probabilities, options)
            self.assertLess(
                np.max(np.abs(analytic - numerical) / (1 + np.abs(analytic))), 2e-8
            )
            np.testing.assert_allclose(
                log_probability_jacobian(*probabilities, **options),
                analytic * np.array(probabilities),
                atol=2e-14,
                rtol=2e-14,
            )

    def test_shared_path_covariance_against_independent_density(self):
        for a in (-0.2, 0.0, 0.2):
            qs = (0.25, 1.0)
            means, covariance = observation_moments(
                distance=0.2, drift=a, sigma=0.3, discount1=qs[0], discount2=qs[1]
            )
            reference_means = np.array([density_moment(q, a=a) for q in qs])
            reference_covariance = np.array(
                [
                    [
                        density_moment(qi + qj, a=a)
                        - reference_means[i] * reference_means[j]
                        for j, qj in enumerate(qs)
                    ]
                    for i, qi in enumerate(qs)
                ]
            )
            np.testing.assert_allclose(means, reference_means, atol=2e-13, rtol=2e-12)
            np.testing.assert_allclose(
                covariance, reference_covariance, atol=2e-13, rtol=2e-12
            )
            self.assertGreater(covariance[0, 1], 0)
            self.assertGreater(np.linalg.eigvalsh(covariance)[0], 0)

    def test_negative_drift_small_discount_covariance_keeps_tiny_gap(self):
        options = {
            "distance": 0.2,
            "drift": -1.0,
            "sigma": 0.3,
            "discount1": 1e-8,
            "discount2": 2e-8,
        }
        _, covariance = observation_moments(**options)
        with mp.workdps(90):
            x, a, sigma = [mp.mpf(options[k]) for k in ("distance", "drift", "sigma")]
            qs = [mp.mpf(options[k]) for k in ("discount1", "discount2")]

            def transform(q):
                return mp.exp(-x * (a + mp.sqrt(a * a + 2 * q * sigma**2)) / sigma**2)

            reference = np.array(
                [
                    [
                        float(transform(qi + qj) - transform(qi) * transform(qj))
                        for qj in qs
                    ]
                    for qi in qs
                ]
            )
        np.testing.assert_allclose(covariance, reference, rtol=2e-13, atol=0)

    def test_broadcast_and_unknown_distance_scaling(self):
        probabilities = [density_moment(q, a=-0.2) for q in (0.25, 1.0)]
        result = inverse_parameters(
            *probabilities, distance=[0.2, 0.6], discount1=0.25, discount2=1.0
        )
        np.testing.assert_allclose(
            result, [[-0.2, 0.3], [-0.6, 0.9]], atol=2e-12, rtol=2e-11
        )
        means, covariance = observation_moments(
            distance=[0.2, 0.6],
            drift=[-0.2, -0.6],
            sigma=[0.3, 0.9],
            discount1=0.25,
            discount2=1.0,
        )
        np.testing.assert_allclose(means[0], means[1], atol=2e-15, rtol=2e-14)
        np.testing.assert_allclose(covariance[0], covariance[1], atol=2e-15, rtol=2e-14)

    def test_strict_feasibility_and_resolution_rejections(self):
        options = {"distance": 0.2, "discount1": 0.5, "discount2": 1.0}
        for pair in ((1, 0.5), (0.5, 0), (0.5, 0.5), (0.5, 0.25), (0.5, 0.1)):
            with self.assertRaises(ValueError):
                inverse_parameters(*pair, **options)
        with self.assertRaises(ArithmeticError):
            inverse_parameters(0.5, np.nextafter(0.25, 1.0), **options)
        with self.assertRaises(ArithmeticError):
            inverse_parameters(0.6, np.nextafter(0.6, 0.0), **options)
        with self.assertRaises(ArithmeticError):
            inverse_parameters(
                0.6,
                np.nextafter(0.6, 0),
                distance=0.2,
                discount1=1.0,
                discount2=np.nextafter(1.0, np.inf),
            )
        for changed in ({"distance": 0}, {"discount1": 0}, {"discount2": 0.5}):
            with self.assertRaises(ValueError):
                inverse_parameters(0.8, 0.7, **(options | changed))

    def test_unrepresentable_parameters_jacobian_and_covariance_rejected(self):
        with self.assertRaises(ArithmeticError):
            inverse_parameters(0.8, 0.5, distance=1e308, discount1=1, discount2=4)
        pair = (np.exp(-400.0), np.nextafter(0.0, 1.0))
        options = {"distance": 0.2, "discount1": 0.25, "discount2": 1.0}
        self.assertTrue(np.isfinite(inverse_parameters(*pair, **options)).all())
        self.assertTrue(np.isfinite(log_probability_jacobian(*pair, **options)).all())
        with self.assertRaises(ArithmeticError):
            inverse_jacobian(*pair, **options)
        with self.assertRaises(ArithmeticError):
            observation_moments(
                distance=0.2, drift=-1, sigma=0.3, discount1=1e-300, discount2=2e-300
            )


if __name__ == "__main__":
    unittest.main()
