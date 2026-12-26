from fractions import Fraction as F
from itertools import permutations
from math import prod
import random
import unittest

from allocate import candidates, distribution, feasible
from budget_eval import plans


class TestAllocation(unittest.TestCase):
    def test_probability(self):
        r = random.Random(640)
        for n in range(6):
            for _ in range(15):
                rows = [[r.randrange(20) for _ in range(4)] for _ in range(n)]
                for add in (True,False):
                    def objective(b):
                        q = [F(sum(row[:k+1])+k+1, sum(row)+4)
                             for k,row in zip(b,rows,strict=True)]
                        return (sum(q) if add else prod(q), -sum(abs(k-1) for k in b))
                    d = {b:objective(b) for b in feasible(n)}
                    self.assertEqual(set(candidates(rows,add)),
                                     {b for b,v in d.items() if v == max(d.values())})

    def test_equal_optima(self):
        opts = ((0,1,2),(1,0,2))
        self.assertEqual(distribution(opts,"permuted"), {opts[0]:3,opts[1]:3})
        self.assertEqual(distribution(opts,"source"), {opts[1]:1})
        self.assertEqual(distribution(opts,"reverse"), {opts[0]:1})
        x = [[4,3,1,0],[4,3,1,0],[0,0,10,0]]
        for p in permutations(range(3)):
            front = max(candidates([x[j] for j in p]))
            orig = max(candidates(x),key=lambda b:tuple(b[j] for j in p))
            self.assertEqual(front, tuple(orig[i] for i in p))

    def test_identity(self):
        z = [[0]*4 for _ in range(64)]
        self.assertEqual(plans(z,[3,5,2])["product"], ((1,1,1),))
        self.assertEqual(len(feasible(5)), 51)


if __name__ == "__main__":
    unittest.main()
