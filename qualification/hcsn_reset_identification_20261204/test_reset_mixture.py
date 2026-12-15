"""Independent distribution identities and behavioral identification checks."""

import unittest
import numpy as np
from scipy.integrate import quad
from scipy.stats import invgauss

import reset_mixture as r


class ResetMixtureTests(unittest.TestCase):
    def test_density_and_survival_against_scipy_distribution(self):
        support = np.array([0.25, 0.65, 1.3])
        for v in [0.8, 1.4]:
            times = np.geomspace(0.015, 8, 17)
            for events in [np.ones(17, bool), np.zeros(17, bool)]:
                actual = r.log_kernel(times, events, np.full(17, v), support, 0.6)
                for j, x in enumerate(support):
                    distribution = invgauss(mu=0.6**2 / (v * x), scale=x*x / 0.6**2)
                    expected = distribution.logpdf(times) if events[0] else distribution.logsf(times)
                    np.testing.assert_allclose(actual[:, j], expected, rtol=1e-11, atol=1e-11)

    def test_kernel_integrates_to_survival_complement(self):
        support = np.array([0.25, 0.65, 1.3])
        for x in support:
            for v in [0.8, 1.4]:
                survival = np.exp(r.log_kernel([1.2], [False], [v], support, 0.6))[0]
                j = np.flatnonzero(support == x)[0]
                mass = quad(lambda t: float(np.exp(r.log_kernel(
                    [t], [True], [v], support, 0.6)[0, j])), 0, 1.2, epsabs=1e-11)[0]
                self.assertAlmostEqual(mass + survival[j], 1, places=10)

    def test_refractory_censor_has_no_information_and_event_is_rejected(self):
        matrix, _ = r.normalize_rows(r.log_kernel([0, 0.05, 0.12], [False]*3,
                                    [0.8]*3, [0.25, 0.65, 1.3], 0.6, 0.12))
        self.assertEqual(r.evaluate(matrix, [0.2, 0.5, 0.3])[3], 0)
        with self.assertRaises(ValueError):
            r.log_kernel([0.12], [True], [0.8], [0.25, 0.65], 0.6, 0.12)

    def test_tangent_derivatives(self):
        data = r.sample_intervals(65043, 400, [0.25, 0.65, 1.3], [0.25, 0.5, 0.25])
        a, _ = r.normalize_rows(r.log_kernel(data['times'], data['events'],
                                           data['speeds'], [0.25, 0.65, 1.3], 0.6, 0.12))
        w = np.array([0.2, 0.5, 0.3]); z = np.array([0.4, -0.7, 0.3]); e = 1e-5
        f, g, h, _ = r.evaluate(a, w)
        plus, minus = r.evaluate(a, w+e*z), r.evaluate(a, w-e*z)
        self.assertAlmostEqual((plus[0]-minus[0])/(2*e), g@z, places=8)
        np.testing.assert_allclose((plus[1]-minus[1])/(2*e), h@z, atol=1e-8)
        self.assertAlmostEqual(g@w, -1, places=12)

    def test_three_independent_solvers_agree_and_newton_descends(self):
        support = np.array([0.25, 0.65, 1.3])
        data = r.sample_intervals(65047, 2048, support, [0.25, 0.5, 0.25])
        a, _ = r.normalize_rows(r.log_kernel(data['times'], data['events'],
                                           data['speeds'], support, 0.6, 0.12))
        w, trace = r.newton_simplex(a)
        reference, _ = r.slsqp_simplex(a)
        em, _ = r.em_simplex(a)
        self.assertLessEqual(r.evaluate(a, w)[3], 1e-8)
        self.assertTrue(np.all(np.diff(trace[:, 1]) <= 3e-14))
        np.testing.assert_allclose(w, reference, atol=1e-6)
        np.testing.assert_allclose(w, em, atol=1e-6)
        bad = np.array([0.8, 0.1, 0.1])
        self.assertLessEqual(r.evaluate(a, bad)[0]-r.evaluate(a, w)[0],
                             r.evaluate(a, bad)[3]+1e-10)

    def test_boundary_optimum_and_unidentifiable_duplicate_support(self):
        support = np.array([0.25, 0.65, 1.3])
        data = r.sample_intervals(65051, 2048, support, [1., 0., 0.])
        a, _ = r.normalize_rows(r.log_kernel(data['times'], data['events'],
                                           data['speeds'], support, 0.6, 0.12))
        w, _ = r.newton_simplex(a)
        self.assertLessEqual(r.evaluate(a, w)[3], 1e-8)
        duplicate = np.column_stack((a[:, 0], a[:, 0], a[:, 2]))
        self.assertEqual(r.evaluate(duplicate, [0.2, 0.5, 0.3])[0],
                         r.evaluate(duplicate, [0.5, 0.2, 0.3])[0])

    def test_equal_mean_reset_is_not_equal_renewal_variance(self):
        support, weights = np.array([0.25, 0.65, 1.3]), np.array([0.25, 0.5, 0.25])
        mixture = r.renewal_moments(support, weights, 0.8)
        point = r.renewal_moments(np.array([support@weights]), np.ones(1), 0.8)
        self.assertEqual(mixture['mean_interval'], point['mean_interval'])
        self.assertGreater(mixture['variance_interval'], point['variance_interval'])
        self.assertGreater(mixture['limiting_count_fano'], point['limiting_count_fano'])

    def test_invalid_observation_flags_and_matrices_rejected(self):
        for flags in [[np.nan], [2], ['False']]:
            with self.assertRaises(ValueError):
                r.log_kernel([1.], flags, [0.8], [0.25, 0.65], 0.6)
        for matrix in [np.empty((0, 2)), [[1., np.nan]], [[1., -1.]], [[0., 0.]]]:
            with self.assertRaises(ValueError):
                r.evaluate(matrix, [0.5, 0.5])
        self.assertTrue(np.isfinite(r.nll(np.array([[-1., -2.]]), [1, 0])))

    def test_far_tail_event_does_not_require_survival_subtraction(self):
        logk = r.log_kernel([1e10], [True], [1.], [.25, .65], .6)
        self.assertTrue(np.all(np.isfinite(logk)))

    def test_zero_probability_trial_backtracks_instead_of_aborting(self):
        matrix = np.repeat(np.eye(3), [1, 3, 6], axis=0)
        weights, _ = r.newton_simplex(matrix)
        np.testing.assert_allclose(weights, [.1, .3, .6], atol=1e-8)
        self.assertLessEqual(r.evaluate(matrix, weights)[3], 1e-8)


if __name__ == '__main__':
    unittest.main()
