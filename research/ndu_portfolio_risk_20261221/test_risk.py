import unittest

import numpy as np

from risk import certainty_equivalent, ce_value_and_grad, oce_value_and_grad, selected_oce_terms


def softmax(logits):
    weights = np.exp(logits - np.max(logits, axis=-1, keepdims=True))
    return weights / weights.sum(axis=-1, keepdims=True)


class RiskTests(unittest.TestCase):
    def test_affine_limit(self):
        probabilities = np.array([0.2, 0.3, 0.5])
        rewards = np.array([-0.7, 0.2, 0.9])
        mean = np.sum(probabilities * rewards)
        value, reward_gradient, logit_gradient = ce_value_and_grad(probabilities, rewards, 0)
        self.assertAlmostEqual(float(value), mean)
        np.testing.assert_allclose(reward_gradient, probabilities)
        np.testing.assert_allclose(logit_gradient, probabilities * (rewards - mean))
        np.testing.assert_allclose(ce_value_and_grad(probabilities, rewards, 1e-10)[2], logit_gradient, atol=1e-9)

    def test_cash_invariance_monotonicity_and_zero_support(self):
        probabilities = np.array([0.3, 0.7, 0])
        rewards = np.array([-0.2, 0.9, -1e4])
        values = [float(certainty_equivalent(probabilities, rewards, gamma)) for gamma in [0, 1, 5, 20]]
        self.assertTrue(all(left >= right for left, right in zip(values, values[1:])))
        shifted = certainty_equivalent(probabilities, rewards + 1e6, 5)
        self.assertAlmostEqual(float(shifted) - 1e6, values[2], places=8)
        self.assertAlmostEqual(float(certainty_equivalent(probabilities, np.ones(3) * 0.4, 20)), 0.4)

    def test_recursive_tower_with_once_only_costs(self):
        outer = np.array([0.4, 0.6])
        inner = np.array([[0.2, 0.8], [0.7, 0.3]])
        rewards = np.array([[-0.1, 1.0], [0.3, 0.7]])
        costs = np.array([0.07, 0.11])
        for gamma in [0, 1, 5, 20]:
            nested = certainty_equivalent(outer, certainty_equivalent(inner, rewards, gamma) - costs, gamma)
            flat = certainty_equivalent((outer[:, None] * inner).ravel(), (rewards - costs[:, None]).ravel(), gamma)
            self.assertAlmostEqual(float(nested), float(flat), places=12)

    def test_gradients_match_finite_differences(self):
        logits = np.array([-0.8, 0.3, 0.6])
        rewards = np.array([-0.2, 0.4, 0.8])
        epsilon = 1e-5
        for gamma in [0, 1e-8, 0.2, 5]:
            _, reward_gradient, logit_gradient = ce_value_and_grad(softmax(logits), rewards, gamma)
            for index in range(3):
                direction = np.eye(3)[index] * epsilon
                observed_logits = (certainty_equivalent(softmax(logits + direction), rewards, gamma) - certainty_equivalent(softmax(logits - direction), rewards, gamma)) / (2 * epsilon)
                observed_rewards = (certainty_equivalent(softmax(logits), rewards + direction, gamma) - certainty_equivalent(softmax(logits), rewards - direction, gamma)) / (2 * epsilon)
                self.assertAlmostEqual(float(observed_logits), logit_gradient[index], places=7)
                self.assertAlmostEqual(float(observed_rewards), reward_gradient[index], places=7)

    def test_oce_lower_bound_and_envelope_gradient(self):
        probabilities = np.array([[0.2, 0.8], [0.6, 0.4]])
        rewards = np.array([[-0.1, 0.9], [0.2, 0.7]])
        exact = ce_value_and_grad(probabilities, rewards, 5)
        at_optimum = oce_value_and_grad(probabilities, rewards, exact[0], 5)
        for observed, expected in zip(at_optimum[:3], exact):
            np.testing.assert_allclose(observed, expected, atol=1e-12)
        np.testing.assert_allclose(at_optimum[3], 0, atol=1e-12)
        for displacement in [-0.3, -0.1, 0.1, 0.3]:
            lower = oce_value_and_grad(probabilities, rewards, exact[0] + displacement, 5)[0]
            self.assertTrue(np.all(lower < exact[0]))

    def test_selected_path_exact_expectation_and_ratio_bias(self):
        probabilities = np.array([0.3, 0.7])
        rewards = np.array([-0.2, 0.9])
        exact = ce_value_and_grad(probabilities, rewards, 5)
        score = np.eye(2) - probabilities[None, :]
        for critic in [float(exact[0]), 0.2]:
            terms = selected_oce_terms(rewards, critic, 5)
            selected_logit_gradient = np.sum(probabilities[:, None] * terms[2][:, None] * score, axis=0)
            population = oce_value_and_grad(probabilities, rewards, critic, 5)
            np.testing.assert_allclose(selected_logit_gradient, population[2], atol=1e-12)
        naive_single_sample = -np.sum(probabilities[:, None] * score, axis=0) / 5
        np.testing.assert_allclose(naive_single_sample, 0, atol=1e-12)
        self.assertGreater(float(np.linalg.norm(exact[2] - naive_single_sample)), 0.1)

    def test_observed_input_conditioning_is_not_pooled_risk(self):
        probabilities = np.array([[0.5, 0.5], [0.5, 0.5]])
        rewards = np.array([[0.1, 0.1], [0.9, 0.9]])
        conditional = certainty_equivalent(probabilities, rewards, 5).mean()
        pooled = certainty_equivalent((probabilities / 2).ravel(), rewards.ravel(), 5)
        self.assertGreater(float(conditional), float(pooled) + 0.2)

    def test_invalid_inputs(self):
        for probabilities, rewards, gamma in [([0.1, 0.2], [0, 1], 1), ([-0.1, 1.1], [0, 1], 1), ([0.5, 0.5], [0, np.nan], 1), ([0.5, 0.5], [0, 1], -1), ([], [], 1)]:
            with self.assertRaises(ValueError):
                certainty_equivalent(probabilities, rewards, gamma)
        with self.assertRaises(ValueError):
            selected_oce_terms([0], [0], 0)


if __name__ == "__main__":
    unittest.main()
