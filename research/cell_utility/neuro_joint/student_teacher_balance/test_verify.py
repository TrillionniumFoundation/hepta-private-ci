from fractions import Fraction as Q
from unittest import TestCase
from . import verify as v


class Intervals(TestCase):
    def test_extremes(self):
        for x in (Q(1),Q(1025,1024),Q(16385,16384),Q(99,100)):
            for k in (-5000,-1,0,1,5000):
                lo,hi=v.power(x,k)
                z=x**k*v.S
                self.assertLessEqual(lo,z)
                self.assertLessEqual(z,hi)

    def test_product(self):
        a=v.pair(Q(3,7))
        b=v.pair(Q(5,3))
        lo,hi=v.mul(a,b)
        self.assertLessEqual(lo,5*Q(v.S,7))
        self.assertLessEqual(5*Q(v.S,7),hi)
