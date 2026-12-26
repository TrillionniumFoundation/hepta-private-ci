from fractions import Fraction as F
from itertools import combinations
from unittest import TestCase
from .cover import certificate


class Cover(TestCase):
    def test_equality_and_lower_bound(self):
        rows = [[F(1),F(3),F(4)],[F(),F(2),F(10)]]
        self.assertEqual(certificate(rows,[2],[F(),F()]),0)
        self.assertEqual(certificate(rows,[1],[F(),F()]),9)
        for ids,t in (([0,0],[0,0]),([-1],[0,0]),([0],[-1,1]),([0],[1])):
            with self.assertRaises(ValueError):
                certificate(rows,ids,t)

    def test_k4(self):
        rows = [[F(j in e) for j in range(4)] for e in combinations(range(4),2)]
        for ids in combinations(range(4),2):
            for t in (F(0),F(1,3),F(1)):
                self.assertEqual(certificate(rows,ids,[t]*6),1)
