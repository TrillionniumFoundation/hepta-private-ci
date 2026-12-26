from fractions import Fraction as F
from itertools import combinations,product
from unittest import TestCase
from .limit import bounds,census,ex_ante


class Budget(TestCase):
    def test_exact_frontier(self):
        for k in range(1,6):
            for weights in product((1,2,3),repeat=k):
                groups = [(len(z),sum(z)) for j in range(k+1) for z in combinations(weights,j)]
                for limit in range(1,k+1):
                    d = bounds(weights,limit*10)
                    self.assertEqual(d["min_edges"],min(n for n,s in groups if s*20>=sum(weights)*19))
                    self.assertEqual(d["oracle_with_budget"],max(s for n,s in groups if n<=limit))
                    self.assertEqual(d["feasible"],d["min_edges"]<=limit)

    def test_epochs_distinct(self):
        d = census([(1,0,1)]*2+[(1,0,2),(1,0,3),(2,0,3),(1,2,0)],20)
        self.assertEqual(d["oracle_per_batch"]["2"],5)
        self.assertEqual(d["oracle_with_budget"],3)
        self.assertEqual(d["multiplicity"],{"1":4,"2":1})
        self.assertEqual(F(ex_ante(47)),8)

    def test_invalid(self):
        for rows in ([(1,2,2)],[(1,2,1)]*9,[(0,1,3)]):
            self.assertRaises(ValueError,census,rows,30)
        self.assertRaises(ValueError,bounds,[0],1)
