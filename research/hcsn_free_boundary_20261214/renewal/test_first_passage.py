"""Independent density integrals and numerical differentiation of renewal laws."""

import math
import unittest

import numpy as np
from numpy.testing import assert_allclose
from scipy.integrate import quad

from first_passage import delayed_renewal, discounted_first_passage, first_passage


def density(s, x, mu, sigma):
    if s <= 0:
        return 0.0
    return x / (sigma * math.sqrt(2 * math.pi * s**3)) * math.exp(
        -(x + mu * s)**2 / (2 * sigma**2 * s))


def central_difference(function, values, h=2e-6):
    values = np.asarray(values, dtype=float)
    gradient = []
    for i in range(len(values)):
        step = h * max(1, abs(values[i]))
        plus, minus = values.copy(), values.copy()
        plus[i] += step
        minus[i] -= step
        gradient.append((function(plus) - function(minus)) / (2 * step))
    return np.asarray(gradient)


class FirstPassageTests(unittest.TestCase):
    def test_independent_density_quadrature(self):
        for x, mu, sigma, t in [(0.3, -0.4, 0.6, 0.7), (0.7, 0, 0.8, 1.2),
                                 (0.4, 0.6, 0.7, 2.0), (1.3, -1.1, 0.4, 1.8)]:
            with self.subTest(parameters=(x, mu, sigma, t)):
                reference = quad(density, 0, t, args=(x, mu, sigma), epsabs=2e-13,
                                 epsrel=2e-12)[0]
                result = first_passage(x, mu, sigma, t)
                assert_allclose(result.probability, reference, rtol=2e-11, atol=2e-13)
                assert_allclose(result.jacobian[3], density(t, x, mu, sigma), rtol=2e-13)

    def test_all_four_coordinates(self):
        for point in [[0.4, -0.25, 0.7, 1.3], [0.6, 0.5, 0.4, 0.9], [0.3, 0, 0.9, 1.7]]:
            result = first_passage(*point)
            numerical = central_difference(lambda a: first_passage(*a).probability, point)
            numerical_log = central_difference(lambda a: first_passage(*a).log_probability, point)
            assert_allclose(result.jacobian, numerical, rtol=3e-8, atol=1e-9)
            assert_allclose(result.log_jacobian, numerical_log, rtol=3e-8, atol=1e-9)

    def test_zero_drift_and_broadcast(self):
        x = np.array([[0.2], [0.8]])
        t = np.array([0.3, 1.0, 2.5])
        result = first_passage(x, 0, 0.6, t)
        expected = np.array([[math.erfc(v / (0.6 * math.sqrt(2 * s))) for s in t]
                             for v in x[:, 0]])
        self.assertEqual(result.jacobian.shape, (2, 3, 4))
        assert_allclose(result.probability, expected, rtol=3e-15)
        self.assertTrue(np.all(np.diff(result.probability, axis=1) > 0))

    def test_rare_log_tail_survives_value_underflow(self):
        point = [40.0, 0.0, 1.0, 1.0]
        result = first_passage(*point)
        self.assertEqual(float(result.probability), 0.0)
        self.assertLess(float(result.log_probability), -800)
        self.assertTrue(np.isfinite(result.log_jacobian).all())
        numerical = central_difference(lambda a: first_passage(*a).log_probability, point)
        assert_allclose(result.log_jacobian, numerical, rtol=2e-8, atol=2e-6)

    def test_small_noise_deterministic_contact_is_resolved(self):
        # Independent 110-digit evaluations retained in the numerical review.
        for sigma in (1e-5, 1e-7, 1e-9, 1.0423174293933057e-12):
            result = first_passage(1., -1., sigma, 1.)
            assert_allclose(result.probability, .5 + sigma / math.sqrt(8 * math.pi),
                            rtol=2e-14, atol=0)
            assert_allclose(result.jacobian[2], .19947114020071635,
                            rtol=2e-10, atol=0)
            assert_allclose(result.jacobian[1] * sigma, -1 / math.sqrt(2 * math.pi),
                            rtol=3e-11, atol=0)

    def test_discount_recovers_deterministic_limit(self):
        g, log_g = discounted_first_passage(1., -1., 1e-9, 2., 1.)
        assert_allclose([g, log_g], [math.exp(-1), -1], rtol=3e-15)
        # The tiny tilted-drift increment matters at the contact itself.
        for sigma, reference in ((1e-7, .18393974260012155),
                                 (1e-9, .18393972080586515)):
            value, _ = discounted_first_passage(1., -1., sigma, 1., 1.)
            assert_allclose(value, reference, rtol=3e-13, atol=0)

    def test_value_derivative_survives_probability_underflow(self):
        result = first_passage(4e-99, 0., 1e-100, 1.)
        self.assertEqual(float(result.probability), 0.)
        log_expected = math.log(2) - 800 - .5 * math.log(2 * math.pi) + 100 * math.log(10)
        assert_allclose(result.jacobian[0], -math.exp(log_expected), rtol=2e-12)
        self.assertNotEqual(float(result.jacobian[0]), 0.)

    def test_discounted_integral_and_q_zero(self):
        for mu in [-0.4, 0, 0.6]:
            x, sigma, t = 0.5, 0.7, 1.4
            first = first_passage(x, mu, sigma, t)
            g0, log0 = discounted_first_passage(x, mu, sigma, t, 0)
            assert_allclose([g0, log0], [first.probability, first.log_probability], atol=1e-14)
            for q in [0.2, 3.0]:
                expected = quad(lambda s: math.exp(-q * s) * density(s, x, mu, sigma),
                                0, t, epsabs=2e-13, epsrel=2e-12)[0]
                actual, log_actual = discounted_first_passage(x, mu, sigma, t, q)
                assert_allclose(actual, expected, rtol=2e-11, atol=2e-13)
                self.assertLess(actual, g0)
                assert_allclose(math.exp(log_actual), actual)

    def test_positive_drift_defective_limit(self):
        result = first_passage(0.4, 0.6, 0.7, 500)
        expected = math.exp(-2 * 0.6 * 0.4 / 0.7**2)
        assert_allclose(result.probability, expected, rtol=2e-14)
        self.assertLess(result.probability, 1)

    def test_invalid_domain(self):
        for point in [(0, 0, 1, 1), (1, np.nan, 1, 1), (1, 0, -1, 1),
                      (1, 0, 1, 0), (np.inf, 0, 1, 1)]:
            with self.subTest(point=point), self.assertRaises(ValueError):
                first_passage(*point)
        for q in [-1, np.nan, np.inf]:
            with self.assertRaises(ValueError):
                discounted_first_passage(1, 0, 1, 1, q)
        with self.assertRaises(ValueError):
            first_passage(np.ones(2), np.ones(3), 1, 1)

    def test_complex_values_are_not_silently_discarded(self):
        for index in range(4):
            args = [0.3, -0.2, 0.7, 1.0]
            args[index] = np.array([complex(args[index], 0.1)])
            with self.assertRaises(ValueError):
                first_passage(*args)
        with self.assertRaises(ValueError):
            discounted_first_passage(.3, -.2, .7, 1., np.array(.1 + .2j))
        for index in range(6):
            args = [0.3, 0.4, -0.2, 0.7, 1.0, 0.2]
            args[index] = np.array(complex(args[index], 0.1))
            with self.assertRaises(ValueError):
                delayed_renewal(*args)
        with self.assertRaises(ValueError):
            delayed_renewal(.3, .4, -.2, .7, 1., .2, velocity=np.array(.1j))


class RenewalTests(unittest.TestCase):
    def test_second_arrival_independent_convolution(self):
        x0, xr, mu, sigma, t, delay = 0.28, 0.45, -0.3, 0.6, 1.7, 0.4
        available = t - delay
        def integrand(s):
            inner = quad(density, 0, available - s, args=(xr, mu, sigma),
                         epsabs=2e-11, epsrel=2e-10)[0]
            return density(s, x0, mu, sigma) * inner
        reference = quad(integrand, 0, available, epsabs=2e-10, epsrel=2e-9)[0]
        actual = delayed_renewal(x0, xr, mu, sigma, t, delay)
        assert_allclose(actual.arrival_probabilities[1], reference, rtol=3e-9, atol=3e-10)

    def test_all_seven_coordinates_and_moving_frame(self):
        def mean(a):
            return delayed_renewal(*a[:6], velocity=a[6]).expected_count
        for point in [[0.3, 0.4, -0.35, 0.65, 1.7, 0.31, 0.12],
                      [0.4, 0.5, 0.3, 0.8, 1.2, 0.4, -0.2]]:
            result = delayed_renewal(*point[:6], velocity=point[6])
            numerical = central_difference(mean, point)
            assert_allclose(result.jacobian, numerical, rtol=2e-7, atol=2e-9)
            moving = delayed_renewal(point[0], point[1], point[2] - point[6], *point[3:6])
            assert_allclose(result.arrival_probabilities, moving.arrival_probabilities, atol=0)

    def test_moments_intensity_and_monotonicity(self):
        times = [0.15, 0.3, 0.7, 1.5, 3.0]
        means = []
        for t in times:
            result = delayed_renewal(0.3, 0.4, -0.5, 0.7, t, 0.2)
            means.append(result.expected_count)
            self.assertGreaterEqual(result.intensity, 0)
            self.assertGreaterEqual(result.second_moment + 1e-14, result.expected_count**2)
            self.assertGreaterEqual(result.second_moment, result.expected_count)
            self.assertTrue(np.all(np.diff(result.arrival_probabilities) <= 1e-14))
        self.assertTrue(np.all(np.diff(means) > 0))
        self.assertGreater(means[-1], 1)
        single = delayed_renewal(0.3, 0.4, -0.5, 0.7, 0.15, 0.2)
        self.assertEqual(single.expected_count, single.second_moment)

    def test_budget_and_invalid_inputs(self):
        self.assertEqual(len(delayed_renewal(0.3, 0.4, 0, 0.7, 1, 0.25,
                                            max_terms=4).arrival_probabilities), 4)
        with self.assertRaises(ValueError):
            delayed_renewal(0.3, 0.4, 0, 0.7, np.nextafter(1., 2.), 0.25, max_terms=4)
        for budget in [0, -1, True, 2.5]:
            with self.assertRaises(ValueError):
                delayed_renewal(0.3, 0.4, 0, 0.7, 1, 0.2, max_terms=budget)
        for index in [0, 1, 3, 4, 5]:
            args = [0.3, 0.4, -0.2, 0.7, 1.0, 0.2]
            args[index] = 0
            with self.assertRaises(ValueError):
                delayed_renewal(*args)
        for velocity in [np.inf, np.nan, [0, 1]]:
            with self.assertRaises(ValueError):
                delayed_renewal(0.3, 0.4, -0.2, 0.7, 1, 0.2, velocity=velocity)


if __name__ == "__main__":
    unittest.main()
