"""Direct evaluation of every threshold side on small independent panels."""
from itertools import combinations
import unittest

import numpy as np

from .decisions import fixed, policies, report, scan, selection, weights


def brute(y, a, b, w, scale):
    knots = sorted(set(a) | set(b) | {0, 1})
    def loss(t, p, after):
        return sum(weight * (t*(1-label) if (v > t or (v == t and not after))
                             else (1-t)*label) for label, v, weight in zip(y, p, w, strict=True)) / scale
    return {(t, side): loss(t, a, side) - loss(t, b, side)
            for t in knots for side in (True, False) if not side or t < 1}


class TestDecisions(unittest.TestCase):
    def test_every_side_against_direct_cost(self):
        rng = np.random.default_rng(521)
        for size in range(1, 24):
            for _ in range(8):
                a, b = rng.integers(0, 11, (2, size))/10
                y = rng.integers(0, 2, size)
                w = rng.integers(1, 6, size)
                expected = brute(y, a, b, w, 3)
                actual = scan(y, a, b, w, 3)
                for key, op in (("worst", min), ("best", max)):
                    row = actual[key]
                    self.assertAlmostEqual(row["gain"], op(expected.values()))
                    self.assertAlmostEqual(row["gain"], expected[row["t"], row["right_limit"]])
                    self.assertAlmostEqual(row["gain"], row["ref_loss"] - row["candidate_loss"])
                direct = np.average((a-y)**2 - (b-y)**2, weights=w) * w.sum() / 3
                self.assertAlmostEqual(actual["brier_sum_gain"], direct)
                self.assertAlmostEqual(actual["negative_area"] + direct / 2, actual["positive_area"])

    def test_crossing_between_breakpoints(self):
        y = np.array([1, 0])
        a, b = np.full(2, .8), np.full(2, .2)
        v = scan(y, a, b, np.ones(2), 1)
        self.assertEqual(v["intervals"], 3)
        for label in ("positive_area", "negative_area"):
            self.assertAlmostEqual(v[label], .09)
        self.assertAlmostEqual(v["helped_width"], .3)
        self.assertAlmostEqual(v["hurt_width"], .3)
        self.assertAlmostEqual(v["tied_width"], .4)
        self.assertTrue(v["worst"]["right_limit"])
        self.assertFalse(v["best"]["right_limit"])
        self.assertAlmostEqual(v["worst"]["gain"], -.6)
        self.assertAlmostEqual(v["best"]["gain"], .6)

    def test_at_zero_and_at_one(self):
        x, y = np.array([0.]), np.array([1.])
        v = scan(y, y, x, y, 1)
        self.assertTrue(v["worst"]["right_limit"])
        self.assertEqual(v["worst"]["t"], 0)
        self.assertEqual(v["worst"]["gain"], -1)
        self.assertEqual(v["best"]["gain"], 0)
        u = scan(x, x, y, y, 1)
        self.assertFalse(u["worst"]["right_limit"])
        self.assertEqual(u["worst"]["t"], 1)
        self.assertEqual(u["worst"]["gain"], -1)
        t = scan(y, x, x, y, 1)
        self.assertEqual(t["tied_width"], 1)
        self.assertEqual(t["negative_area"], 0)
        self.assertEqual(t["contamination_tie"], 0)
        with self.assertRaises(ValueError):
            scan(y, y + .01, x, y, 1)

    def test_equal_dialogue_weight(self):
        ids = np.array([3, 10, 3, 3, 10])
        w, scale = weights(ids, 3)
        self.assertTrue(np.array_equal(w, np.tile([2, 3, 2, 2, 3], 3)))
        self.assertEqual(scale, 18)
        self.assertEqual(w.sum() / scale, 2)
        y = np.array([0, 1, 1, 0, 1])
        a, b = np.ones((3, 5)), np.zeros((3, 5))
        row = report(y, ids, a, b)
        self.assertAlmostEqual(row["dialogues"]["brier_sum_gain"], -2/3)
        self.assertAlmostEqual(row["steps"]["brier_sum_gain"], -1)
        self.assertAlmostEqual(row["fixed"]["0.5"]["gain"], -1/3)
        self.assertAlmostEqual(row["fixed"]["0.5"]["fee_per_switch"], -.1)

    def test_trigger_rules_with_ties(self):
        ref = np.array([.2, .51, .5, .85])
        new = np.array([.5, .49, .25, .91])
        y, w = np.array([1., 0., 1., 1.]), np.ones(4)
        p = policies(ref, new)
        for t in (.2, .25, .49, .5, .51, .85):
            a = {k: fixed(y, ref, v, w, 1, 1, t) for k, v in p.items()}
            self.assertEqual(a["add_only"]["per_seed_cancelled"], 0)
            self.assertEqual(a["cancel_only"]["per_seed_added"], 0)
            self.assertAlmostEqual(a["add_only"]["gain"] + a["cancel_only"]["gain"],
                                   a["replace"]["gain"])
        self.assertTrue(np.array_equal(p["gap"], np.array([.5, .51, .25, .85])))
        self.assertIsNone(fixed(y, ref, ref, w, 1, 1, .5)["fee_per_switch"])

    def test_actual_selection_enumeration(self):
        for v in ([.1, .2, -.3, .15, .1, .04], [0., .1, .2], [.1, .2, .3], [-.1, -.2]):
            a = selection(np.array(v))
            m = len(v)
            for k in range(m + 1):
                exact = [sum(row) for row in combinations(v, k)]
                if min(exact) <= 1e-12:
                    m = len(v) - k
                if str(k) in a["subset_bounds"]:
                    self.assertTrue(np.allclose(a["subset_bounds"][str(k)], [min(exact), max(exact)]))
            self.assertEqual(m, a["min_omitted_for_nonpositive"])
