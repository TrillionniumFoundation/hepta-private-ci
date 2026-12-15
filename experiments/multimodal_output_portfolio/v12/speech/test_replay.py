"""Small independent checks, no external ASR or repository data needed."""
from itertools import combinations
import unittest

import numpy as np

from replay import SIZE, allocate, features, frontier, joint_moments, window_value


class ReplayTest(unittest.TestCase):
    def test_tied_select_matches_enumeration(self):
        rng = np.random.default_rng(135)
        for _ in range(10):
            x, a, b = rng.integers(0, 2, size=(3, SIZE))
            for k in range(SIZE+1):
                rows = np.zeros((0, SIZE))
                best = float("-inf")
                for subset in combinations(range(SIZE), k):
                    row = np.zeros(SIZE)
                    row[list(subset)] = 1
                    val = x @ row
                    if val > best:
                        best = val
                        rows = row[None, :]
                    elif val == best:
                        rows = np.vstack([rows, row])
                self.assertTrue(np.allclose(allocate(x, k), rows.mean(0)))
                self.assertTrue(np.any((allocate(x, k, stable=True) == rows).all(1)))
                outcomes = a[None, :] + (b-a)[None, :] * rows
                target = np.exp(3 * (1-outcomes.mean(1))).mean()
                self.assertAlmostEqual(joint_moments(x, a, b, k)[0], target)

    def test_no_within_block_target(self):
        calendar = np.tile(np.arange(10), 6)
        target = np.arange(len(calendar))
        edited = target.copy()
        edited[20:30] += 100
        a, b = [window_value(calendar, v) for v in (target, edited)]
        np.testing.assert_array_equal(a[20:30], b[20:30])
        self.assertNotEqual(a[0], b[0])

    def test_marginal_and_batch_risk_differ(self):
        a = np.array([0, 1] * 5)
        b = 1 - a
        # Every place-first switch exchanges failure with success. The
        # expected hit count stays five, but a random subset can cluster loss.
        p = allocate(np.zeros(10))
        self.assertEqual((a+p*(b-a)).sum(), 5)
        self.assertGreater(joint_moments(np.zeros(10), a, b)[0], np.exp(1.5))

    def test_consistent_feedback_has_no_added_information(self):
        year = np.tile(np.arange(10), 6)
        slots = np.zeros((60, 5), int)
        slots[:, 2] = year % 2
        score = features(year, {"same_wav": slots})["same_wav_date"]
        np.testing.assert_array_equal(score, window_value(year, score))
        out = frontier(year, 1-score, score)
        self.assertEqual(out["budgets"][5]["date_best"], 60)
        self.assertEqual(out["budgets"][5]["oracle"], 60)

    def test_invalid_sizes_and_scores(self):
        for x in (np.zeros(11), np.zeros((1, 10)), np.zeros(0), np.full(10, np.nan)):
            with self.assertRaises(ValueError):
                allocate(x)
        for k in (True, 1.0, -1, 11):
            with self.assertRaises(ValueError):
                allocate(np.zeros(10), k)


if __name__ == "__main__":
    unittest.main()
