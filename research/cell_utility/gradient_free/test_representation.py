import unittest

import numpy as np

import hybrid as h
from . import representation as r


class RepresentationTests(unittest.TestCase):
    def test_rank96_hashing_does_not_depend_on_future_batches(self):
        first = r.hashed().transform(["abc 123", "separate words"])
        all_rows = r.hashed().transform(["abc 123", "separate words", "other hidden words"])
        self.assertEqual(all_rows.shape, (3, 97))
        np.testing.assert_array_equal(first, all_rows[:2])
        np.testing.assert_allclose(np.sum(first[:, :-1]**2, axis=1), [96, 96])
        self.assertEqual(r.hashed().bytes(), 0)

    def test_refresh_does_not_mutate_frozen_vocabulary(self):
        texts = [f"initial token{i%123} part{i%130}" for i in range(380)]
        base, x = r.initial(texts, np.arange(len(texts)) % 60)
        original = base.vectors.get_feature_names_out()
        future = texts+["unforeseenfuture unknownword"]*15
        p, projected = r.rebuild("P", future, base.vectors)
        refreshed, updated = r.rebuild("R", future, base.vectors)
        np.testing.assert_array_equal(original, base.vectors.get_feature_names_out())
        np.testing.assert_array_equal(original, p.vectors.get_feature_names_out())
        self.assertIn("word__unforeseenfuture", refreshed.vectors.get_feature_names_out())
        self.assertEqual(updated.shape[1], x.shape[1])
        self.assertEqual(updated.shape, projected.shape)

    def test_fixed_step_bound_and_optimal_gap(self):
        rng = np.random.default_rng(129)
        x = h.augment(rng.normal(size=(130, 9)))
        y = rng.normal(size=(130, 8))
        best = h.readout(x, y)
        gd, schedule = r.linear_gd(x, y, steps=4)
        result = r.error(x, y, gd, best, schedule)
        def value(w):
            return (np.sum((x @ w-y)**2)+h.RIDGE*np.sum(w*w))/(2*len(x))
        self.assertAlmostEqual(result["loss_gap"], value(gd)-value(best))
        self.assertLessEqual(result["weight_gap"], result["norm_bound"])

    def test_factor_sum_and_paired_draws(self):
        scores = dict(F=dict(bp=.3, ridge=.4), R=dict(bp=.7, ridge=.6))
        parts = r.contrast(scores, "R")
        self.assertAlmostEqual(parts["interaction"], -.2)
        self.assertAlmostEqual(parts["feature"], .3)
        self.assertAlmostEqual(parts["model"], 0)
        draws = r.resample(np.r_[np.zeros(60), np.ones(60)], np.arange(120) % 10)
        np.testing.assert_array_equal(draws["total"], [.5, .5])
        with self.assertRaises(ValueError):
            r.resample(np.zeros(120), np.zeros(120))

    def test_class_order_and_filtered_subsets(self):
        truth = np.array([0, 0, 7, 103, 103])
        scores = np.array([[1., 0.], [0., 1.], [.1, .8], [.1, .2]])
        active = np.array([0, 103])
        acc = r.per_class(scores, truth, active)
        self.assertEqual(r.summary(acc, active), dict(old=.5, new=1., total=.75))
