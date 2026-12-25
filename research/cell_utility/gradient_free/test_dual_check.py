import unittest

import numpy as np
from scipy import sparse

import hybrid as h
from . import dual_check as d


class DualTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(710)
        self.x = sparse.csr_matrix(h.augment(rng.normal(size=(87, 13))*(rng.random((87, 13)) > .5)))
        self.y = np.eye(8)[np.arange(87) % 8]

    def test_partial_tile_lower_triangle(self):
        x = self.x.toarray()
        expected = x @ x.T+h.RIDGE*np.eye(len(x))
        for tile in (1, 17, d.BLOCK):
            matrix, _ = d.lower_gram(self.x, tile=tile)
            np.testing.assert_allclose(np.tril(matrix), np.tril(expected), atol=1e-12)
            self.assertTrue(matrix.flags.f_contiguous)
        for tile in (0, d.BLOCK+1):
            with self.assertRaises(ValueError):
                d.lower_gram(self.x, tile)

    def test_same_solution_and_primal_dual_residuals(self):
        w, record = d.solve(self.x, self.y, tile=17)
        expected = h.readout(self.x.toarray(), self.y)
        np.testing.assert_allclose(w, expected, atol=1e-12)
        self.assertTrue(record["in_place"])
        self.assertLess(max(record["dual"], record["primal"]), 1e-11)
        approx, report = d.capped(self.x, self.y)
        self.assertTrue(all(i == 2 for i in report["exits"]))
        np.testing.assert_allclose(approx, expected, atol=1e-4)

    def test_input_integrity(self):
        with self.assertRaises(ValueError):
            d.solve(self.x, self.y[:-1])
        with self.assertRaises(ValueError):
            d.lower_gram(sparse.csr_matrix((12001, 1)))
