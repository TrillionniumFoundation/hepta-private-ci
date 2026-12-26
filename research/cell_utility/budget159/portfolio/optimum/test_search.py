from fractions import Fraction as F
from itertools import combinations
from random import Random
from unittest import TestCase
from ..select import value
from .search import optimum


class Exact(TestCase):
    def test_exhaustive(self):
        rng = Random(87142)
        for n in (3,5,7):
            for _ in range(16):
                rows = [[F(rng.randrange(5),rng.randrange(1,19)) for _ in range(n)] for _ in range(7)]
                for k in range(1,n+1):
                    witness,q,_ = optimum(rows,k)
                    self.assertEqual(q,max(value(rows,ids) for ids in combinations(range(n),k)))
                    self.assertEqual(value(rows,witness),q)

    def test_padding(self):
        for rows in ([[0,0,0]],[[1,1,0],[0,0,0]],[[0,1,2],[0,1,2]]):
            ids,q,_ = optimum(rows,2)
            self.assertEqual(len(set(ids)),2)
            self.assertEqual(q,value(rows,range(3)))

    def test_greedy_loses(self):
        rows = [[1,1,0],[1,1,0],[1,0,1],[1,0,1],[0,1,0],[0,0,1]]
        ids,q,_ = optimum(rows,2)
        self.assertEqual(set(ids),{1,2})
        self.assertEqual(q,6)
