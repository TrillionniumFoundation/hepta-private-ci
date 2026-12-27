"""Small independent-density, derivative and domain checks for the inverse."""

import unittest

import numpy as np
from scipy.integrate import quad

from inverse import (
    inverse_elasticity,
    inverse_jacobian,
    inverse_parameters,
    relative_condition_number,
)


class DualRiskInverseTests(unittest.TestCase):
    def test_independent_first_hit_density_identifies_physical_parameters(self):
        x, a, sigma, q = 0.3, 0.2, 0.4, 0.7

        def density(t):
            return (
                x
                / (sigma * np.sqrt(2 * np.pi * t**3))
                * np.exp(-((x + a * t) ** 2) / (2 * sigma**2 * t))
            )

        hit = quad(density, 0, np.inf, epsabs=2e-13, epsrel=2e-13)[0]
        discounted = quad(
            lambda t: np.exp(-q * t) * density(t), 0, np.inf, epsabs=2e-13, epsrel=2e-13
        )[0]
        np.testing.assert_allclose(
            inverse_parameters(hit, discounted, distance=x, discount=q),
            [a, sigma],
            atol=2e-12,
            rtol=2e-12,
        )

    def test_absolute_jacobian_against_five_point_differences(self):
        p = np.array([0.8, 0.6])
        jac = inverse_jacobian(*p, distance=0.2, discount=0.7)
        numerical = np.empty((2, 2))
        for column in range(2):
            step = np.zeros(2)
            step[column] = 1e-5
            vals = [
                inverse_parameters(*(p + k * step), distance=0.2, discount=0.7)
                for k in [-2, -1, 1, 2]
            ]
            numerical[:, column] = (vals[0] - 8 * vals[1] + 8 * vals[2] - vals[3]) / (
                12e-5
            )
        np.testing.assert_allclose(jac, numerical, atol=2e-8, rtol=2e-8)

    def test_adjacent_probabilities_do_not_lose_the_log_gap(self):
        hit = 1e-100
        discounted = np.nextafter(hit, 0)
        result = inverse_parameters(hit, discounted, distance=0.2, discount=0.7)
        self.assertTrue(np.isfinite(result).all())
        self.assertTrue((result > 0).all())
        self.assertGreater(float(relative_condition_number(hit, discounted)), 1e15)

    def test_distance_scale_and_broadcasting(self):
        result = inverse_parameters(
            0.8, 0.6, distance=np.array([0.2, 0.6]), discount=0.7
        )
        np.testing.assert_allclose(result[1], 3 * result[0], atol=2e-15, rtol=2e-15)
        self.assertEqual(
            inverse_jacobian(
                0.8, 0.6, distance=np.array([0.2, 0.6]), discount=0.7
            ).shape,
            (2, 2, 2),
        )

    def test_invalid_channels_and_unrepresentable_outputs_are_not_clipped(self):
        for hit, discounted in [(1, 0.5), (0, 0), (0.5, 0.5), (0.5, 0.6), (0.5, -0.1)]:
            with self.assertRaises(ValueError):
                inverse_parameters(hit, discounted, distance=0.2, discount=0.7)
        for x, q in [(0, 0.7), (0.2, 0), (np.inf, 0.7)]:
            with self.assertRaises(ValueError):
                inverse_parameters(0.8, 0.6, distance=x, discount=q)
        with self.assertRaises(ArithmeticError):
            inverse_parameters(0.8, 0.6, distance=1e-300, discount=1e-300)
        hit, discounted = 1e-300, np.nextafter(1e-300, 0)
        self.assertTrue(np.isfinite(inverse_elasticity(hit, discounted)).all())
        with self.assertRaises(ArithmeticError):
            inverse_jacobian(hit, discounted, distance=0.2, discount=0.7)


if __name__ == "__main__":
    unittest.main()
