import itertools
import unittest
import numpy as np
import duet_bound as db


class TestBound(unittest.TestCase):
    def test_exhaustive(self):
        rng = np.random.default_rng(1001)
        for _ in range(8):
            v, a = rng.integers(0, 4, size=(2, 2, 3))
            h,c,m = db.capacities(v,a)
            budgets = [0,1,3,7,10,24,1000]
            reference = np.zeros(len(budgets), int)
            for choice in itertools.product([False,True],repeat=9):
                mask = np.array(choice).reshape(3,3)
                valid = np.array(budgets) >= c[mask].sum()
                reference[valid] = np.maximum(reference[valid], m[mask].sum())
            np.testing.assert_array_equal(db.knapsack(c,m,budgets),reference)
            self.assertEqual(int(h.sum()+c.sum()), int(v.sum()*a.sum()))

    def test_perfect(self):
        v = np.eye(10, dtype=int)
        self.assertEqual(db.bound(v,v)["zero_conflict_and_zero_wrong_max_correct"], 10)

    def test_total_alias(self):
        v = np.ones((10,1),dtype=int)
        result = db.bound(v,v)
        self.assertEqual(result["smallest_conflict_cost_for_positive_correct"],90)
        self.assertEqual(result["unconstrained_max_correct"],1)
        self.assertEqual(result["zero_conflict_and_zero_wrong_max_correct"],0)


if __name__ == "__main__":
    unittest.main()
