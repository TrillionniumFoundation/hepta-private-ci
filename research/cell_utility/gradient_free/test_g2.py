import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import g2, study2


class LibraryTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(365)
        self.x = h.augment(rng.normal(size=(160, 8)))
        self.y = np.eye(10)[rng.integers(0, 10, len(self.x))]

    def test_cached_swaps_match_explicit_refit(self):
        rng = np.random.default_rng(19)
        bank = rng.normal(size=(self.x.shape[1], h.WIDTH+13))
        catalog = g2.Catalog(self.x, self.y, bank)
        for index in [15, 2, 46, 20]:
            candidates = sorted(set(range(bank.shape[1])) - set(np.delete(catalog.active, index)))
            values = {}
            for candidate in candidates:
                subset = catalog.active[:-1].copy()
                subset[index] = candidate
                b = bank[:, subset]
                z = h.hidden(self.x, b)
                values[candidate] = h.loss(z, self.y, b, h.readout(z, self.y))
            catalog.swap(index)
            self.assertEqual(catalog.active[index], min(values, key=values.get))
            self.assertEqual(len(set(catalog.active)), h.WIDTH+1)

    def test_cap_no_gradient_and_report_budget(self):
        y = self.y.argmax(axis=1)
        with patch.object(h, "gradients", side_effect=AssertionError("unexpected BP")):
            *points, receipt = g2.train((self.x, self.y, self.x, y), 11, tuple(range(13)))
            *_, other = g2.train((self.x, self.y, self.x, (y+1) % 10), 11, tuple(range(13)))
        self.assertEqual(receipt, other)
        self.assertLessEqual(receipt["columns"], 512)
        self.assertEqual(receipt["new_comparisons"], (receipt["columns"]-h.WIDTH)*12)
        self.assertTrue(np.all(np.diff([r["fit"] for r in points]) < 1e-11))

    def test_gate_rejects_missing_and_lower_scores(self):
        baseline = dict(inner=True, archive=h.SHA, summary=dict(column_search=dict(mean_accuracy=.75)))
        trials = {s: dict(g2=dict(trace=[dict(dev_accuracy=.74)])) for s in study2.tuned.INNER}
        self.assertFalse(study2.gate(trials, baseline)["passes"])
        trials.pop(next(iter(trials)))
        with self.assertRaises(ValueError):
            study2.gate(trials, baseline)
