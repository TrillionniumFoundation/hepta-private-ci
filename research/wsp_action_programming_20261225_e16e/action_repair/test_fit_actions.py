import unittest
import numpy as np
from fit_actions import direct, objective, trust_quadratic


class FittingTest(unittest.TestCase):
    def test_direct_exact_orthogonal_ball(self):
        parameters, result = direct(np.eye(3), np.array([2., 0., 0.]), np.ones(3), 1.)
        np.testing.assert_allclose(parameters, [1., 0., 0.], atol=1e-12)
        self.assertAlmostEqual(result["loss"], 1.)
        self.assertTrue(result["numerical_surrogate_optimality"])

    def test_gradient_finite_difference(self):
        matrix = np.array([[1., 2.], [-2., 1.], [.2, .3]])
        target, weights, parameters = np.array([.1, -.3, .2]), np.array([.2, .3, .5]), np.array([.1, .1])
        _, gradient = objective(matrix, target, weights, parameters)
        for coordinate in range(2):
            shift = np.eye(2)[coordinate] * 1e-6
            difference = (objective(matrix, target, weights, parameters + shift)[0] - objective(matrix, target, weights, parameters - shift)[0]) / 2e-6
            self.assertAlmostEqual(gradient[coordinate], difference, places=8)

    def test_rank_deficient_quadratic(self):
        result = trust_quadratic(np.array([[1., 1.], [1., 1.]]), np.ones(2), np.ones(2), 2.)
        np.testing.assert_allclose(result, [.5, .5], atol=1e-12)


if __name__ == "__main__":
    unittest.main()
