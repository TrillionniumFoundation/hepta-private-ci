from math import sqrt
import unittest

import numpy as np

from prefix import Q
from .mechanisms import MESSAGES, METHODS, PENALTIES, clean, encode, latest, logical_bytes, sensitivity
from .population import moments, populations


class ScalingTests(unittest.TestCase):
    def setUp(self):
        self.tasks = [[(0, (1,) + (0,) * 63, 0), (1, (0, 1) + (0,) * 62, 2)],
                      [], [(2, (1,) * 64, 6)]]
        self.weights = np.asarray([1/6, 1/6, 1/3])

    def test_empty_slot_keeps_denominator(self):
        _, _, weights = next(populations(self.tasks))
        np.testing.assert_array_equal(weights, self.weights)
        for width in (8, 64):
            g, _ = moments(self.tasks, weights, width)
            self.assertAlmostEqual(float(np.trace(g, axis1=1, axis2=2).sum()), 2/3)

    def test_task_zeroing_respects_both_bounds(self):
        for width in (8, 64):
            g, b = moments(self.tasks, self.weights, width)
            for other in ([0., 0., 1/3], [1/6, 1/6, 0.]):
                h, c = moments(self.tasks, np.asarray(other), width)
                norm = sqrt(np.sum(np.triu(g - h)**2) + np.sum((b - c)**2))
                self.assertLessEqual(norm, sensitivity("moments", 1., 3, 1) + 1e-12)
                for penalty in PENALTIES:
                    diff = clean(g, b, penalty) - clean(h, c, penalty)
                    self.assertLessEqual(np.linalg.norm(diff), sensitivity("direct", penalty, 3, 1))

    def test_noiseless_limit(self):
        for width in (8, 64):
            g, b = moments(self.tasks, self.weights, width)
            for penalty in PENALTIES:
                reference = clean(g, b, penalty)
                for method in METHODS:
                    computed = latest(g, b, reference, penalty, method, 0., np.random.default_rng(1))
                    np.testing.assert_allclose(computed, reference, atol=1e-12)

    def test_output_range_with_expanded_projection(self):
        w = np.full((3, 9, 8), 100.)
        heads, n = encode(w, 8)
        self.assertEqual(n, 3)
        self.assertTrue(np.all(np.abs(heads).sum(axis=2) < 8 * Q))
        self.assertTrue(np.all(heads[:, :, 13:64] == 0))

    def test_repeating_a_donor_is_not_additional_privacy(self):
        for method in METHODS:
            for count in MESSAGES:
                reference = sensitivity(method, .5, 60, count)
                self.assertEqual(reference, sensitivity(method, .5, 60, count, 100))
                self.assertLess(sensitivity(method, .5, 6000, count), reference)
            self.assertGreater(sensitivity(method, .5, 60, 17), sensitivity(method, .5, 60, 1))
            self.assertGreater(logical_bytes(method, 64, 1), logical_bytes(method, 8, 1))
