import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import g1, g3, study3


class RefreshTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(400)
        self.x = h.augment(rng.normal(size=(115, 12)))
        self.y = np.eye(10)[rng.integers(0, 10, len(self.x))]

    def test_ordinal_and_conditional_codes(self):
        rng, b, _ = g1.init(self.x, self.y, 23)
        z = h.hidden(self.x, b)[:, :-1]
        scores = rng.normal(size=self.y.shape)
        targets = g3.codebook(self.y, z, "C", scores)
        self.assertEqual(len(targets), 2)
        self.assertLessEqual(np.abs(targets[0]).max(), .95)
        self.assertTrue(set(np.unique(targets[1])).issubset({-.8, 0., .8}))
        for src, new in zip(targets, g3.codebook(self.y, z, "C", self.y+2*(scores-self.y))):
            np.testing.assert_array_equal(src, new)
        with self.assertRaises(ValueError):
            g3.codebook(self.y, z, "invalid")

    def test_no_bp_validation_leak_or_excess_capacity(self):
        labels = self.y.argmax(axis=1)
        with patch.object(h, "gradients", side_effect=AssertionError("unexpected BP")):
            for v, width in zip(g3.VARIANTS, [288, 336, 480]):
                *points, work = g3.train((self.x, self.y, self.x, labels), 11, v)
                *_, other = g3.train((self.x, self.y, self.x, (labels+1) % 10), 11, v)
                self.assertEqual(work, other)
                self.assertEqual(work["columns"], [width]*3)
                self.assertEqual(work["new_comparisons"], (width-48)*120)
                self.assertTrue(np.all(np.diff([r["fit"] for r in points]) < 1e-11))

    def test_sweep_boundary(self):
        data = self.x, self.y, self.x, self.y.argmax(axis=1)
        *_, first = g3.train(data, 15, "B", (0, 48))
        *_, second = g3.train(data, 15, "B", (0, 49))
        self.assertEqual(first["swaps"], second["swaps"][:1])
        self.assertEqual(len(second["swaps"]), 2)

    def test_gate_uses_hits_then_endpoint(self):
        baseline = dict(inner=True, archive=h.SHA, summary=dict(column_search=dict(mean_accuracy=.97)))

        def fake(score):
            return dict(trace=[dict(dev_accuracy=score, fit=.02, total_ms=[3.], step=t)
                               for t in h.CHECKPOINTS])
        trials = {s: dict(A=fake(.979), B=fake(.978), C=fake(.969)) for s in study3.tuned.INNER}
        self.assertEqual(study3.gate(trials, baseline)["selected"], "A")
        trials[13]["B"]["trace"][0]["dev_accuracy"] = .99
        summary = study3.gate(trials, baseline)
        self.assertEqual(summary["selected"], "B")
        self.assertEqual(summary["search_ms"], 45.)
        baseline["summary"]["column_search"]["mean_accuracy"] = .98
        self.assertIsNone(study3.gate(trials, baseline)["selected"])
        trials[13]["C"]["trace"].pop()
        with self.assertRaises(ValueError):
            study3.gate(trials, baseline)
