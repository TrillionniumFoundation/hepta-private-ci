from fractions import Fraction
import unittest

import numpy as np

from build_constraints import exact_radius_witness, formal_support, pair_constraint


class ConstraintsTest(unittest.TestCase):
    def test_readout_pairs_match_score_differences(self):
        features = np.array([1.0, 2.0, -0.5])
        scores = np.array([0.0, 0.2, -0.1, 0.3, -0.4, 0.4])
        delta = np.arange(9, dtype=float).reshape(3, 3) / 64
        updated = scores.copy()
        updated[1:4] += delta @ features
        for desired in range(6):
            for competitor in range(6):
                coefficient, gap = pair_constraint(features, scores, desired, competitor)
                self.assertAlmostEqual(coefficient @ delta.ravel() - gap, updated[desired] - updated[competitor])

    def test_exact_bound_including_endpoint(self):
        scores = np.array([0.0, -2.0, 0.0, 0.0, -0.5, 0.5])
        self.assertTrue(exact_radius_witness(np.array([1.0]), scores, 1, 0, Fraction(1))["excluded"])
        self.assertFalse(exact_radius_witness(np.array([1.0]), scores, 1, 0, Fraction(2))["excluded"])
        satisfied = exact_radius_witness(np.array([1.0]), scores, 0, 1, Fraction(0))
        self.assertEqual(satisfied["minimum_norm_lower_bound"], 0.0)
        self.assertFalse(satisfied["excluded"])

    def test_formal_support_keeps_zero_probability_edges(self):
        edges = [[None, [(Fraction(0), 1, 0), (Fraction(1), 2, 0)], None, None, None, None],
                 [None] * 6, [None] * 6]
        self.assertEqual(formal_support(edges, [1, 0, 5]), {0, 1, 2})


if __name__ == "__main__":
    unittest.main()
