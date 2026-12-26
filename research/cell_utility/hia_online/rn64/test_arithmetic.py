from fractions import Fraction as F
from random import Random
import math
import unittest

from .head import exact, hard_case, ordered, winner


def ratios(row):
    return [v.as_integer_ratio() for v in row]


class IntegerDot(unittest.TestCase):
    def test_varied_scales(self):
        rng = Random(5324)
        for _ in range(120):
            a,b = [[math.ldexp(rng.random()-.5,rng.randrange(-450,451)) for j in range(53)]
                   for i in range(2)]
            parent = rng.uniform(-.5,.5)
            value = exact(parent,ratios(a),ratios(b))
            self.assertEqual(value,F(parent)+sum(F(x)*F(y) for x,y in zip(a,b)))

    def test_order_changes_a_tie(self):
        a,b = hard_case()
        self.assertLess(sum(F(v)**2 for v in a),F(1,4))
        mask = (True,True,False,False,True,True)
        real = exact(0.,ratios(a),ratios(b))
        approx = ordered(a,b)
        self.assertEqual(real,F(1,2**56))
        self.assertEqual(winner([0.,real,10.,10.,0.,0.],mask),1)
        self.assertEqual(winner([0.,approx,10.,10.,0.,0.],mask),0)
        a[1],a[2] = a[2],a[1]
        self.assertEqual(ordered(a,b),real)
