from fractions import Fraction as Q
from math import prod
from unittest import TestCase

from . import mean as h


class Product(TestCase):
    def test_exact(self):
        cases = [([1,2,3,4],10,Q(1,2),Q(7,50)),
                 ([0,-1,1],10,Q(1,2),Q(1,50)),([0,0,0],9,Q(1),Q(1,50)),
                 ([-5,12],39,Q(5,39),Q(0)),([0]*47+[700],100,Q(7,100),Q(0))]
        for values,unit,B,M in cases:
            row = h.test(values,unit,B,M)
            factors = prod(B+Q(v,unit) for v in values)
            self.assertEqual(row["passed"],factors>20*(B+M)**len(values))
            lower = Q(row["lower"])
            if not factors:
                self.assertTrue(lower<=-B-M<lower+Q(1,h.GRID))
            if factors:
                self.assertTrue(20*(B+M+lower)**len(values)<=factors)
                self.assertTrue(20*(B+M+lower+Q(1,h.GRID))**len(values)>factors)
        self.assertRaises(ArithmeticError,h.test,[-1,5],9,Q(1,10),Q(0))

    def test_exact_boundary(self):
        at = h.test([19,0],1,Q(1),Q(0))
        higher = h.test([20,0],1,Q(1),Q(0))
        self.assertFalse(at["passed"])
        self.assertEqual(Q(at["lower"]),0)
        self.assertTrue(higher["passed"])
        self.assertGreater(Q(higher["lower"]),0)
