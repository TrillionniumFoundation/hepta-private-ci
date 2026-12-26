from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from . import power as b


class Optimum(TestCase):
    def test_two_constraints(self):
        target=[45,45,10]
        first=[21,3,76]
        second=[3,21,76]
        result=b.bounds(target,first,second,Q(12,100),Q(0))
        self.assertEqual(result["upper"],Q(45,100))
        self.assertLessEqual(result["lower"],result["upper"])
        self.assertGreaterEqual(result["lower"],result["upper"]-Q(1,10000))
        self.assertEqual(result["deterministic"].detected,0)
        for choices in product((0,1),repeat=3):
            if any(sum(v*j for v,j in zip(cost,choices))>12 for cost in (first,second)):
                continue
            self.assertTrue(not any(choices))

    def test_single_active(self):
        target=[50,40,10]
        first=[10,30,60]
        second=[5,20,75]
        cap=Q(1,5)
        for left,right in ((first,second),(second,first)):
            result=b.bounds(target,left,right,cap,Q(0))
            self.assertIsInstance(result["lower"],Q)
            self.assertEqual(result["upper"],Q(19,30))
            self.assertEqual(result["upper"],result["lower"])
            self.assertEqual(set(result["deterministic"].selected),{0})
            self.assertEqual(result["robust"],(0,))
            bad=b.Cut(Q(1,2),2,Q(0),(),(),0)
            self.assertGreaterEqual(b.dual(target,left,right,bad,cap),result["upper"])

    def test_ties(self):
        values=[10**300,10**300+1,10**300,10**300-1]
        self.assertEqual(list(b.order(values,[10**301]*4)),[1,0,2,3])
        self.assertRaises(ArithmeticError,b.bounds,[1,2],[1,2],[0,3],Q(1,2),Q(0))
