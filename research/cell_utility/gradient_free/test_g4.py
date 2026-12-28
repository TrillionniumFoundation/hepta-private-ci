import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import g4, study4


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(215)
        self.x = h.augment(self.rng.normal(size=(135, 7)))
        self.y = np.eye(10)[np.arange(135) % 10]

    def test_every_exchange_equals_full_fit_and_rank_update(self):
        bank = self.rng.normal(size=(self.x.shape[1], h.WIDTH+4))
        library = g4.Exchange(self.x, self.y, bank)
        for _ in range(4):
            base = library.objective()
            actual = library.gains()[0]
            truth = np.empty_like(actual)
            for i, j in np.ndindex(truth.shape):
                active = library.active[:-1].copy()
                active[i] = library.idle[j]
                b = bank[:, active]
                z = h.hidden(self.x, b)
                truth[i, j] = base-2*len(z)*h.loss(z, self.y, b, h.readout(z, self.y))
            np.testing.assert_allclose(actual, truth, atol=2e-10)
            gain = library.step()
            self.assertAlmostEqual(gain, max(0, truth.max()), places=9)
            self.assertAlmostEqual(library.objective(), base-gain, places=9)
            gram = library.gram[np.ix_(library.active, library.active)]
            np.testing.assert_allclose(library.inv @ gram, np.eye(len(gram)), atol=1e-10)
            self.assertEqual(len(set(library.active) & set(library.idle)), 0)

    def test_duplicate_column_stalls(self):
        bank = np.zeros((self.x.shape[1], h.WIDTH+1))
        lib = g4.Exchange(self.x, self.y, bank)
        self.assertEqual(lib.step(), 0.)
        self.assertTrue(lib.stopped)
        self.assertEqual(lib.step(), 0.)
        self.assertEqual(lib.scored, h.WIDTH)

    def test_means_centered_and_sign(self):
        left = self.x[:34, :-1]
        right = self.x[34:, :-1]
        normal = g4.discriminant(g4.moments(left), g4.moments(right))
        self.assertAlmostEqual((h.augment(left) @ normal).mean(), 1.)
        self.assertAlmostEqual((h.augment(right) @ normal).mean(), -1.)
        with self.assertRaises(ValueError):
            g4.dictionary(self.x, self.y, 31, "N")

    def test_scope_counters_and_checkpoints(self):
        truth = self.y.argmax(axis=1)
        with patch.object(h, "gradients", side_effect=AssertionError("unexpected BP")):
            for v, count in zip(g4.VARIANTS, [183, 258, 393]):
                *points, work = g4.train((self.x, self.y, self.x, truth), 21, v)
                *_, other = g4.train((self.x, self.y, self.x, (truth+1) % 10), 21, v)
                self.assertEqual(work, other)
                self.assertLessEqual(work["columns"], count)
                self.assertLessEqual(work["exchanges_scored"], (count-48)*48*120)
                self.assertTrue(np.all(np.diff([r["fit"] for r in points]) < 1e-11))
                self.assertLess(work["max_drift"], 1e-10)

    def test_gate_rejects_missing_variants_and_ineligible_scores(self):
        baseline = dict(inner=True, archive=h.SHA, summary=dict(column_search=dict(mean_accuracy=.97)))
        trials = {s: {v: dict(trace=[dict(dev_accuracy=.96, step=t, fit=.01, total_ms=[1.])
                                     for t in h.CHECKPOINTS]) for v in g4.VARIANTS}
                  for s in study4.tuned.INNER}
        self.assertIsNone(study4.gate(trials, baseline)["selected"])
        trials[13]["S"]["trace"].pop()
        with self.assertRaises(ValueError):
            study4.gate(trials, baseline)
