"""Independent h-transform density and martingale checks for exact transitions."""

import unittest

import numpy as np
from numpy.polynomial.hermite import hermgauss

from gaussian_decoupling_field import GaussianField
from gaussian_exact_transition import sample_transition, transition_mixture


def field_example():
    return GaussianField([[-0.8, 0.2], [0.4, -0.3], [1.1, 0.9]], [1, 2, 0.7],
                         [[0.3, 1.2], [-0.6, 0.7], [1.1, -0.1]], 0.8, 0.6, 0.7, 1.2)


class ExactTransitionTests(unittest.TestCase):
    def test_zero_probability_component_is_never_chosen(self):
        class ZeroDraws(np.random.Generator):
            def random(self, size=None):
                return np.zeros(size)

            def normal(self, size=None):
                return np.zeros(size)

        f = GaussianField([[9, 9], [0, 0]], [0, 1], [[9], [0]], 1, 1, 1, 1)
        x = np.array([[0.2, 0.4]])
        mixture = transition_mixture(f, 0, 1, x)
        actual = sample_transition(f, 0, 1, x, ZeroDraws(np.random.PCG64(0)))
        np.testing.assert_array_equal(actual, mixture['component_means'][:, 1, :])

    def test_mixture_density_equals_independent_heat_transform(self):
        f = field_example()
        start, end = 0.2, 0.9
        x = np.array([[0.1, -0.2]])
        y = np.array([[0.8, -0.3], [-0.5, 0.7], [1.1, 1.2]])
        mix = transition_mixture(f, start, end, x)
        variance = mix['isotropic_component_variance']
        delta = y[:, None, :] - mix['component_means'][0][None, :, :]
        actual = (np.exp(-np.sum(delta**2, axis=2) / (2 * variance)) /
                  (2 * np.pi * variance)) @ mix['probabilities'][0]

        def heat(t, points):
            w = f.ell2 + f.sigma**2 * (f.horizon - t)
            difference = points[:, None, :] - f.centers[None, :, :]
            return (f.ell2 / w) * (np.exp(-np.sum(difference**2, axis=2) / (2 * w)) @
                                  (f.masses / sum(f.masses)))

        brownian_var = f.sigma**2 * (end - start)
        brownian = np.exp(-np.sum((y - x)**2, axis=1) / (2 * brownian_var)) / (
            2 * np.pi * brownian_var)
        expected = brownian * heat(end, y) / heat(start, x)[0]
        np.testing.assert_allclose(actual, expected, rtol=3e-15, atol=1e-16)

    def test_semigroup_preserves_both_backward_blocks(self):
        f = field_example()
        nodes, weights = hermgauss(32)
        grid = np.array([(a, b) for a in nodes for b in nodes])
        quadrature = np.array([a * b / np.pi for a in weights for b in weights])
        x = np.array([[0.1, -0.4], [0.7, 0.5]])
        for start, end in [(0.0, 0.6), (0.4, 1.2)]:
            mix = transition_mixture(f, start, end, x)
            expected = f.evaluate(start, x)
            for i in range(len(x)):
                totals = {k: np.zeros_like(expected[k][i]) for k in ('control_u', 'semantic_u')}
                for j, probability in enumerate(mix['probabilities'][i]):
                    points = mix['component_means'][i, j] + np.sqrt(
                        2 * mix['isotropic_component_variance']) * grid
                    values = f.evaluate(end, points)
                    for key in totals:
                        totals[key] += probability * (quadrature @ values[key])
                for key in totals:
                    np.testing.assert_allclose(totals[key], expected[key][i], atol=2e-12)

    def test_sampling_moments_and_zero_step(self):
        f = field_example()
        x = np.array([[0.1, -0.4]])
        mix = transition_mixture(f, 0, 1.2, x)
        sample = sample_transition(f, 0, 1.2, np.repeat(x, 20000, axis=0),
                                   np.random.default_rng(1186))
        d = mix['component_means'][0] - mix['mean'][0]
        covariance = (d.T * mix['probabilities'][0]) @ d + (
            np.eye(2) * mix['isotropic_component_variance'])
        standard_error = np.sqrt(np.diag(covariance) / len(sample))
        self.assertLess(np.max(np.abs(sample.mean(axis=0) - mix['mean'][0]) /
                                standard_error), 5)
        np.testing.assert_allclose(np.cov(sample.T, bias=True), covariance, atol=0.008)
        rng = np.random.default_rng(19)
        old_state = rng.bit_generator.state
        np.testing.assert_array_equal(sample_transition(f, 0.4, 0.4, x, rng), x)
        self.assertEqual(rng.bit_generator.state, old_state)
        for start, end in [(0.4, 0.1), (0, True), (-1, 0), (0, 2)]:
            with self.assertRaises(ValueError):
                transition_mixture(f, start, end, x)


if __name__ == '__main__':
    unittest.main()
