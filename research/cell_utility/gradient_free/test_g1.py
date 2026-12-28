import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import g1


class DirectedColumns(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(41)
        self.x = h.augment(rng.normal(size=(150, 10)))
        self.y = np.eye(10)[rng.integers(0, 10, len(self.x))]
        self.gram = self.x.T @ self.x + h.RIDGE*np.eye(self.x.shape[1])

    def test_only_discrete_groups_affect_inversion(self):
        rng = np.random.default_rng
        score = rng(42).normal(size=self.y.shape)
        code = g1.targets(self.y, score, rng(43))
        np.testing.assert_array_equal(code, g1.targets(self.y, score+1e-12, rng(43)))
        self.assertTrue(np.isin(code, (-.8, 0., .8)).all())
        np.testing.assert_array_equal(g1.tails(np.ones(80), 8), np.zeros(80))

    def test_direction_solves_target(self):
        rng, b, _ = g1.init(self.x, self.y, 44)
        code = g1.targets(self.y, rng.normal(size=self.y.shape), rng)
        candidates = g1.proposed(self.x, self.gram, code, b[:, :1], rng, 1)
        design = np.vstack((self.x, np.sqrt(h.RIDGE)*np.eye(len(b))))
        rhs = np.vstack((np.arctanh(code), np.zeros((len(b), 8))))
        optimum = np.linalg.lstsq(design, rhs, rcond=None)[0]
        optimum /= np.maximum(1e-8, np.sqrt(np.mean((self.x @ optimum)**2, axis=0)))
        np.testing.assert_allclose(candidates[:, 1:9], optimum, atol=1e-12)
        np.testing.assert_array_equal(candidates[:, 0], b[:, 0])
        self.assertEqual(candidates.shape, (len(b), 49))

    def test_best_candidate_matches_all_full_refits(self):
        rng, b, _ = g1.init(self.x, self.y, 45)
        hidden = h.hidden(self.x, b)
        rest = hidden[:, 1:]
        target = g1.targets(self.y, rest @ h.readout(rest, self.y), rng)
        pool = g1.proposed(self.x, self.gram, target, b[:, :1], rng, 1)
        losses = []
        for proposal in pool.T:
            candidate = b.copy()
            candidate[:, 0] = proposal
            z = h.hidden(self.x, candidate)
            losses.append(h.loss(z, self.y, candidate, h.readout(z, self.y)))
        rng, b, _ = g1.init(self.x, self.y, 45)
        g1.replace(self.x, self.y, b, hidden, self.gram, rng, 1)
        np.testing.assert_allclose(hidden, h.hidden(self.x, b), atol=1e-12)
        self.assertAlmostEqual(min(losses), h.loss(hidden, self.y, b, h.readout(hidden, self.y)))

    def test_no_gradient_or_validation_selection(self):
        records = []
        with patch.object(h, "gradients", side_effect=AssertionError("unexpected BP")):
            for label in (self.y.argmax(axis=1), np.zeros(len(self.y), dtype=int)):
                data = self.x, self.y, self.x, label
                *trace, work = g1.train(data, 13, tuple(range(7)))
                self.assertTrue(np.all(np.diff([r["fit"] for r in trace]) <= 1e-11))
                self.assertIsNone(h.first(trace, (1.1, None)))
                records.append(work)
        self.assertEqual(records[0], records[1])
        self.assertEqual(sum(records[0]["counts"].values()), 6)
