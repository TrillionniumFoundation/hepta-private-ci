import unittest

import numpy as np

from match_eval import vote
from rotate import batch_vote, best, schedule
from switch_fit import select


class TestRotations(unittest.TestCase):
    def test_permutations(self):
        for k in range(6):
            x = schedule(k)
            np.testing.assert_array_equal(x, schedule(k))
            self.assertTrue(np.all(np.bincount(x[:,:18].ravel()) == 72))
            self.assertTrue(np.all(np.bincount(x[:,18:].ravel()) == 48))

    def test_ties_and_inactive(self):
        r = np.random.default_rng(533)
        widths = r.integers(2, 6, 1024)
        choices = r.integers(0, widths[:,None], (len(widths),18))
        winners, costs = batch_vote(choices, widths)
        for n,t,i,j in zip(widths, choices, winners, costs, strict=True):
            self.assertEqual(vote(t, int(n)), (i,j))
        with self.assertRaises(ValueError):
            batch_vote(choices+1, widths)

    def test_pruning(self):
        r = np.random.default_rng(838)
        for k in range(16):
            a = r.integers(0, 9, (4,4,16), dtype=np.int32)
            a[:,2] -= 6
            a[:,2,:k] = 0
            a[:,3] *= 2
            expected = select(a)["plans"]
            check = [[expected[m][f] for f in ("mask", "gain", "cost")]
                     for m in ("protected", "free")]
            self.assertEqual(best(a), check)


if __name__ == "__main__":
    unittest.main()
