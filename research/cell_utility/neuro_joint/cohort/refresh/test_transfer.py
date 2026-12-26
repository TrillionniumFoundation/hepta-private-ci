"""Synthetic endpoint checks. No evaluation files needed."""
import unittest

import numpy as np

from ..links import Moments, coefficients
from .scoring import expected_overlap
from .transfer import (by_service, contrast, observed, reassign, slots,
                       stability, substitute)


class TestTransfer(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(128)
        self.catalog = np.concatenate([self.rng.permutation(26) for _ in range(4)])

    def test_ranks_and_groups(self):
        a = by_service(self.catalog)
        scores = self.rng.normal(size=(3, 2, 2, 104))
        scores[:, 1] = scores[:, 0]
        choices = np.array([[[a[0, 0], a[1, 1]], [a[0, 2], a[0, 3]]],
                            [[a[1, 1], a[0, 3]], [a[1, 1], a[0, 0]]]])
        graph = np.tile(choices[None], (3, 1, 1, 1))
        s = stability(scores, graph, self.catalog)
        self.assertAlmostEqual(s["endpoint_rho"]["mean"], 1.)
        self.assertAlmostEqual(s["service_rho"]["mean"], 1.)
        self.assertEqual(s["address"]["mean"], .25)
        self.assertEqual(s["retained_service"]["mean"], .75)
        self.assertEqual(s["changed_service"]["mean"], .25)
        self.assertEqual(expected_overlap(graph, self.catalog), .25)

    def test_substitution(self):
        def data(n):
            gram = np.broadcast_to(np.eye(321), (n, 321, 321))
            return Moments(gram, self.rng.normal(size=(n, 321)), np.zeros((n, 640)))
        own, donor = data(2), data(104)
        ix = by_service(self.catalog)
        links = np.array([[ix[5, 3], ix[5, 2]], [ix[7, 3], ix[8, 3]]])
        lookup = substitute(own, donor, links, self.catalog)
        for i in range(4):
            for j in range(4):
                if i == j:
                    self.assertFalse(lookup[i, j, 0].any())
                else:
                    np.testing.assert_array_equal(lookup[i, j, 0], lookup[j, i, 0])
                self.assertTrue(lookup[i, j, 1].any())
        actual = observed(lookup[None], links[None], self.catalog)
        np.testing.assert_array_equal(actual[0], coefficients(own, donor, 104, links))
        np.testing.assert_array_equal(slots(links, self.catalog), [[3, 2], [3, 3]])

    def test_permutation_shared_and_distinct(self):
        roster = by_service(self.catalog)
        # Two receivers share the same address; every coherent permutation cancels their losses.
        links = np.array([[[roster[0, 1], roster[1, 2]], [roster[0, 1], roster[0, 2]]]])
        x = np.zeros((1, 4, 4, 2))
        x[0, ..., 0] = np.arange(4)[:, None]
        x[0, ..., 1] = 3 - np.arange(4)[:, None]
        x[0, np.arange(4), np.arange(4), 1] = 1000  # forbidden repeated address
        v = reassign(x, links, self.catalog, draws=255)
        self.assertEqual(v["alternatives"], 22)
        self.assertEqual(v["expected"], 1.5)
        self.assertEqual(v["mc_sd"], 0)
        self.assertEqual(v["p"], 1)

    def test_directions(self):
        a = np.zeros((2, 2, 26))
        b = a + .01
        counts = np.ones((8, 26))
        self.assertTrue(contrast(a, b, counts)["passed"])
        b[:, 1] = -.001
        self.assertFalse(contrast(a, b, counts)["passed"])
