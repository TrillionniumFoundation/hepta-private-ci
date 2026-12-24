import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import exchange_study, g4, g5


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(885)
        self.x = h.augment(rng.normal(size=(200, 13)))
        self.y = np.eye(10)[np.arange(len(self.x)) % 10]

    def test_surrogate_never_increases(self):
        for v in g5.VARIANTS:
            codes = g5.codebook(self.x, self.y, 21, v)
            self.assertTrue(set(np.unique(codes)).issubset({-1., 0., 1.}))
            trace = []
            b = g5.projection(self.x, codes, history=trace)
            self.assertEqual(len(trace), 16)
            self.assertTrue(np.all(np.diff(trace) <= 1e-10))
            np.testing.assert_allclose(g5.projection(self.x, codes), b)
            expected = np.linalg.solve(self.x.T @ self.x + np.eye(self.x.shape[1]), self.x.T @ codes)
            np.testing.assert_allclose(g5.projection(self.x, codes, steps=1), expected)

    def test_clusters_only_split_own_class(self):
        data = g5.codebook(self.x, self.y, 31, "L")[:, 10:]
        for col in data.T:
            ids = np.unique(self.y[col == 1].argmax(axis=1))
            self.assertEqual(len(ids), 1)
            label = ids[0]
            self.assertTrue((col[self.y[:, label] == 0] == -1).all())
            self.assertTrue((col[self.y[:, label] == 1] >= 0).all())

    def test_budget_no_hidden_grad_and_head_isolation(self):
        truth = self.y.argmax(axis=1)
        with patch.object(h, "gradients", side_effect=AssertionError("unexpected BP")):
            for v in g5.VARIANTS:
                with patch.object(h, "readout", side_effect=AssertionError("feedback")):
                    bank = g5.dictionary(self.x, self.y, 73, v)
                prefix = g4.dictionary(self.x, self.y, 73, "P")
                np.testing.assert_array_equal(prefix, bank[:, :prefix.shape[1]])
                data = self.x, self.y, self.x, truth
                *points, work = exchange_study.train(data, 73, v, g5.dictionary)
                *_, other = exchange_study.train((*data[:3], (truth+1) % 10), 73, v, g5.dictionary)
                self.assertEqual(work, other)
                self.assertLessEqual(work["columns"], 512)
                self.assertTrue(np.all(np.diff([r["fit"] for r in points]) < 1e-11))

    def test_fail_closed_on_bad_library(self):
        data = self.x, self.y, self.x, self.y.argmax(axis=1)
        with self.assertRaises(ValueError):
            list(exchange_study.train(data, 13, "X", g5.dictionary))
        with self.assertRaises(ValueError):
            list(exchange_study.train(data, 13, "D", lambda *args: np.zeros((14, 513))))
