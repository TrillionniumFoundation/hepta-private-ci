import unittest

import numpy as np

from control_bounds import conditional_kernel_bound
from risk import certainty_equivalent


class ControlBoundTests(unittest.TestCase):
    def test_tight_endpoint_and_small_risk_limit(self):
        rewards = np.array([2.0, 0.0])
        source = np.array([1.0, 0.0])
        for distance in (0.0, 1e-8, 0.01, 0.5, 1.0):
            target = np.array([1 - distance, distance])
            for gamma in (0.0, 1e-10, 1.0, 20.0, 1000.0):
                actual = float(certainty_equivalent(source, rewards, gamma)
                               - certainty_equivalent(target, rewards, gamma))
                expected = conditional_kernel_bound(distance, 2, gamma)
                self.assertAlmostEqual(actual, expected, places=12)

    def test_random_laws_reward_error_and_action_mixture(self):
        random = np.random.default_rng(7321)
        for gamma in (0, 1e-8, 1, 5, 20):
            source = random.dirichlet(np.ones(7), size=100)
            target = random.dirichlet(np.ones(7), size=100)
            rewards = random.uniform(-0.1, 1, size=(100, 7))
            other = random.uniform(-0.1, 1, size=(100, 7))
            values = certainty_equivalent(source, rewards, gamma)
            alternative = certainty_equivalent(target, other, gamma)
            distance = np.abs(source - target).sum(-1) / 2
            bounds = np.array([conditional_kernel_bound(item, 1.1, gamma)
                               for item in distance]) + np.abs(rewards - other).max(-1)
            self.assertTrue(np.all(np.abs(values - alternative) <= bounds + 1e-12))
            mixing = random.uniform(0, 1, size=(100, 1))
            mixture = certainty_equivalent(mixing * source + (1 - mixing) * target, rewards, gamma)
            component = np.maximum(values, certainty_equivalent(target, rewards, gamma))
            self.assertTrue(np.all(mixture <= component + 1e-12))

    def test_invalid_bounds_are_rejected(self):
        for inputs in ((-0.1, 1, 1), (1.1, 1, 1), (0.5, -1, 1),
                       (0.5, 1, -1), (np.nan, 1, 1), (0.5, np.inf, 1)):
            with self.assertRaises(ValueError):
                conditional_kernel_bound(*inputs)

    def test_simultaneous_diversification_has_interior_optimum(self):
        probabilities = np.array([0.5, 0.5])
        first = np.array([0.0, 2.0])
        second = np.array([2.0, 0.0])
        for gamma in (0.1, 1, 5):
            alone = certainty_equivalent(probabilities, first, gamma)
            balanced = certainty_equivalent(probabilities, (first + second) / 2, gamma)
            self.assertAlmostEqual(float(balanced), 1.0, places=12)
            self.assertGreater(float(balanced), float(alone))
            for weight in (0.0, 0.25, 0.75, 1.0):
                payoff = weight * first + (1 - weight) * second
                self.assertLess(float(certainty_equivalent(probabilities, payoff, gamma)), 1.0)


if __name__ == "__main__":
    unittest.main()
