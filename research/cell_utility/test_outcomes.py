from fractions import Fraction
from itertools import permutations
import unittest

import numpy as np
from outcomes import evaluate, features, fit, score


def group(outcomes, scores):
    return [(y, {"a": s}) for y, s in zip(outcomes, scores, strict=True)]


class Outcomes(unittest.TestCase):
    def test_ties_and_invariance(self):
        g = group([1, 1, 0, 0], [2, 3, 3, 1])
        r = evaluate([g], "a")
        self.assertEqual(r["top_reward"], 0.5)
        self.assertEqual(r["within_task_auc"], 0.625)
        for p in permutations(g):
            self.assertEqual(evaluate([p], "a"), r)

    def test_task_weighting(self):
        groups = [group([0, 1, 0, 0], [0, 1, 0, 0]), group([1, 0, 1, 0], [0, 1, 0, 1]),
                  group([1]*4, [1]*4)]
        r = evaluate(groups, "a")
        self.assertEqual(r["within_task_auc"], 0.5)
        self.assertEqual((r["mixed_tasks"], r["pairs"]), (2, 7))
        self.assertAlmostEqual(r["top_reward"], 2/3)
        self.assertIsNone(evaluate(groups[2:], "a")["within_task_auc"])

    def test_reject_missing_runs_or_invalid_outcomes(self):
        for g in (group([0], [1]), group([0, 1, 1, 2], [1]*4)):
            with self.assertRaises(ValueError):
                evaluate([g], "a")

    def test_fit_and_score(self):
        x, y = np.zeros((2, 64), dtype=int), np.array([0, 1])
        x[1, 0] = 1
        self.assertEqual(features(x, y).shape, (82,))
        critic = fit([("a", x, y, 0), ("b", x, y, 1)])
        heads = {"after_user": [[0]*64+[1], [0]*65], "after_tool": [[0]*65, [0]*64+[1]]}
        r = score(x, y, heads, critic)
        self.assertEqual(r["candidate"], 1)
        self.assertEqual(r["replies"], Fraction(1, 2))
        self.assertTrue(0 < r["critic"] < 0.5)
        heads["after_tool"][1][-1] = 0
        with self.assertRaises(ValueError):
            score(x, y, heads, critic)
