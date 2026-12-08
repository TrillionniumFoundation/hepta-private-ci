"""Finite-law independent checks of joint kernel scores and U statistics."""

import itertools
import math
import unittest

import numpy as np

from .joint_kernel_v4 import kernel, sample_score


def observation(image_bit, audio_bit, text=(0, 0)):
    return {"image": np.full((3, 16, 16), image_bit * 255, dtype=np.uint8),
            "audio": np.full(1024, audio_bit * 32767, dtype=np.int16),
            "video": np.zeros((4, 3, 16, 16), dtype=np.uint8), "text": np.array(text, dtype=np.int64)}


class JointKernelTests(unittest.TestCase):
    def test_joint_dependence_is_detected_when_both_marginals_are_identical(self):
        values = [observation(i, a) for i, a in itertools.product((0, 1), repeat=2)]
        matrix = np.array([[kernel(left, right) for right in values] for left in values])
        left, right = np.array([.5, 0., 0., .5]), np.array([0., .5, .5, 0.])
        self.assertGreater(float(np.linalg.eigvalsh(matrix).min()), 0.)
        np.testing.assert_array_equal(left.reshape(2, 2).sum(0), right.reshape(2, 2).sum(0))
        np.testing.assert_array_equal(left.reshape(2, 2).sum(1), right.reshape(2, 2).sum(1))
        difference = left - right
        self.assertGreater(float(difference @ matrix @ difference), .1)

    def test_U_statistic_matches_exact_population_score_in_expectation(self):
        values = [observation(0, 0), observation(1, 0), observation(1, 1)]
        probabilities, truth = [.2, .5, .3], [.45, .1, .45]
        matrix = np.array([[kernel(left, right) for right in values] for left in values])
        exact = 2 * np.array(probabilities) @ matrix @ np.array(truth) - np.array(probabilities) @ matrix @ np.array(probabilities)
        for count in (2, 3):
            terms = []
            for indices in itertools.product(range(3), repeat=count):
                mass = math.prod(probabilities[i] for i in indices)
                for target, weight in zip(values, truth, strict=True):
                    terms.append(mass * weight * sample_score([values[i] for i in indices], target)["score"])
            self.assertAlmostEqual(math.fsum(terms), float(exact), places=13)

    def test_repeated_output_values_remain_distinct_particle_indices(self):
        value = observation(1, 0)
        result = sample_score([value, value, value], value)
        self.assertEqual(result["score"], 1.)
        self.assertEqual(result["offdiagonal_pair_kernels"], [[0., 1., 1.], [1., 0., 1.], [1., 1., 0.]])
        self.assertEqual(result["per_particle_score_coefficients"], [0., 0., 0.])

    def test_complete_particle_score_coefficient_has_exact_finite_law_gradient(self):
        values, target = [observation(0, 0), observation(1, 1)], observation(1, 0)
        theta = .35
        probability = 1 / (1 + math.exp(-theta))
        p = np.array([1 - probability, probability])
        derivative = np.array([-1., 1.]) * probability * (1 - probability)
        matrix = np.array([[kernel(left, right) for right in values] for left in values])
        targets = np.array([kernel(value, target) for value in values])
        exact = float(2 * derivative @ (targets - matrix @ p))
        for count in (2, 4):
            estimates = []
            for indices in itertools.product((0, 1), repeat=count):
                row = sample_score([values[i] for i in indices], target)
                estimates.append(math.prod(p[i] for i in indices) * math.fsum(c * (i - probability)
                    for c, i in zip(row["per_particle_score_coefficients"], indices, strict=True)))
            self.assertAlmostEqual(math.fsum(estimates), exact, places=14)

    def test_different_text_classes_use_unit_distance_after_onehot_scaling(self):
        from .joint_kernel_v4 import BANDWIDTHS

        first, second = observation(0, 0, (0, 0)), observation(0, 0, (1, 0))
        self.assertAlmostEqual(kernel(first, second), math.fsum(math.exp(-1 / (2 * h * h)) for h in BANDWIDTHS) / 3, places=15)
        with self.assertRaises(ValueError):
            sample_score([first], second)


if __name__ == "__main__":
    unittest.main()
