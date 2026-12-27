from itertools import combinations
import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import exchange_study, g6


class VotingTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(290)
        self.x = h.augment(self.rng.normal(size=(151, 7)))
        self.y = np.eye(10)[np.arange(len(self.x)) % 10]

    def test_nearest_feasible_vote_group_by_exhaustion(self):
        scores = self.rng.normal(size=(35, 1, 4))
        scores[0] = 0.
        for votes in range(1, 5):
            for label in (1, 0):
                y = np.full((len(scores), 1), label)
                target = g6.project(scores, y, votes)
                count = votes if label else 5-votes
                sign = 1 if label else -1
                self.assertTrue(np.all(np.sum(sign*target >= 1., axis=2) >= count))
                d = np.sum((target-scores)**2, axis=2)
                brute = np.min([np.sum(np.maximum(1.-sign*scores[:, :, subset], 0.)**2, axis=2)
                                for subset in combinations(range(4), count)], axis=0)
                np.testing.assert_allclose(d, brute)
        with self.assertRaises(ValueError):
            g6.project(scores, y, 0)

    def test_group_surrogate_never_increases(self):
        for v, count in g6.VOTES.items():
            weights = g6.balance(self.y, count)
            np.testing.assert_allclose(np.sum(self.y*weights, axis=0)*count,
                                       np.sum((1.-self.y)*weights, axis=0)*(5-count))
            history = []
            b = g6.directions(self.x, self.y, 73, v, history=history)
            self.assertEqual(len(history), 24)
            self.assertTrue((np.diff(history) <= 1e-9).all())
            np.testing.assert_allclose(b, g6.directions(self.x, self.y, 73, v))
        with self.assertRaises(ValueError):
            g6.balance(np.ones((10, 2)), 2)

    def test_no_readout_or_validation_leak(self):
        truth = self.y.argmax(axis=1)
        data = self.x, self.y, self.x, truth
        with patch.object(h, "gradients", side_effect=AssertionError("unexpected BP")):
            for v in g6.VARIANTS:
                with patch.object(h, "readout", side_effect=AssertionError("feedback")):
                    bank = g6.dictionary(self.x, self.y, 31, v)
                self.assertEqual(bank.shape[1], 333)
                *points, work = exchange_study.train(data, 31, v, g6.dictionary)
                *_, other = exchange_study.train((*data[:3], (truth+1) % 10), 31, v, g6.dictionary)
                self.assertEqual(work, other)
                self.assertTrue(np.all(np.diff([r["fit"] for r in points]) < 1e-11))
                self.assertLess(work["max_drift"], 1e-10)
