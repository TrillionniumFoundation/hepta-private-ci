from itertools import permutations, product
import unittest

import numpy as np

from match_eval import vote
from match_fit import optimal, score, stable


class Committee(unittest.TestCase):
    def test_small_assignment(self):
        rng = np.random.default_rng(481)
        for n in range(2, 7):
            for _ in range(5):
                table = rng.integers(0, 4, (n,n))
                best = min((-score(table, candidate), candidate)
                           for candidate in permutations(range(n)))
                self.assertEqual(optimal(table), (-best[0], best[1]))
                chosen, tries = stable(table, rng.integers(0, 4, (n,n)))
                self.assertEqual(sorted(chosen), list(range(n)))
                self.assertLessEqual(tries, n*n)

    def test_early_stop_is_first_forced_decision(self):
        for k in range(1, 6):
            for votes in product(range(3), repeat=k):
                winner, stop = vote(votes, 3)
                forced = []
                for prefix in range(k+1):
                    outcomes = {int(np.bincount(votes[:prefix]+tail, minlength=3).argmax())
                                for tail in product(range(3), repeat=k-prefix)}
                    if len(outcomes) == 1:
                        forced.append(prefix)
                        self.assertEqual(outcomes, {winner})
                self.assertEqual(stop, min(forced))

    def test_identical_ties(self):
        zero = np.zeros((9,9), int)
        self.assertEqual(stable(zero, zero), (tuple(range(9)), 45))
        self.assertEqual(optimal(zero), (0, tuple(range(9))))
        self.assertEqual(vote([0, 0, 1, 1], 2), (0, 2))
        self.assertEqual(vote([1, 1, 0, 0], 2), (0, 4))


if __name__ == "__main__":
    unittest.main()
