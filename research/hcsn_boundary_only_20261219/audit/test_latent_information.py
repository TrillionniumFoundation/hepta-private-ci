"""Independent linear-algebra checks for nuisance projection, without scientific seeds."""

import unittest

import numpy as np

from latent_information import project_information


class InformationTests(unittest.TestCase):
    def test_projection_agrees_with_least_squares_elimination(self):
        generator = np.random.default_rng(45128)
        shared = [generator.normal(size=(12, 4)), generator.normal(size=(9, 4))]
        nuisance = [generator.normal(size=(12, 3)), generator.normal(size=(9, 2))]
        information = project_information(shared, nuisance, noise_std=.03)
        direction = generator.normal(size=4)
        minimum = sum(np.linalg.norm(common @ direction - local @ np.linalg.lstsq(local, common @ direction, rcond=None)[0]) ** 2
                      for common, local in zip(shared, nuisance))
        self.assertAlmostEqual(direction @ information["effective_gram"] @ direction, minimum, places=11)
        np.testing.assert_allclose(information["fisher_information"], information["effective_gram"] / .03 ** 2)
        self.assertGreater(np.min(information["removed_information_eigenvalues"]), -1e-12)

    def test_exact_gauge_rank_and_nuisance_basis_invariance(self):
        nuisance = np.array([[1., 2.], [0., 0.], [0., 0.], [0., 0.]])
        shared = np.array([[1., 1.], [0., 1.], [0., 0.], [0., 0.]])
        information = project_information([shared], [nuisance])
        self.assertEqual((information["trajectory_blocks"][0]["nuisance_rank"], information["effective_numerical_rank"]), (1, 1))
        np.testing.assert_allclose(information["effective_gram"], [[0., 0.], [0., 1.]], atol=1e-14)
        changed = project_information([shared], [nuisance @ np.array([[2., 1.], [-1., 3.]])])
        np.testing.assert_allclose(information["effective_gram"], changed["effective_gram"], atol=1e-14)

    def test_no_nuisance_and_invalid_noise(self):
        shared = np.array([[1., 0.], [0., 2.], [1., 1.]])
        information = project_information([shared], [np.empty((3, 0))])
        np.testing.assert_array_equal(information["known_state_gram"], information["effective_gram"])
        self.assertIsNone(information["fisher_information"])
        for noise in (0., -1., np.nan, np.inf):
            with self.subTest(noise=noise), self.assertRaises(ValueError):
                project_information([shared], [np.zeros((3, 1))], noise_std=noise)


if __name__ == "__main__":
    unittest.main()
