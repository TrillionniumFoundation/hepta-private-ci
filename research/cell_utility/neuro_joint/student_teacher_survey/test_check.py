from fractions import Fraction as Q
from itertools import product
from unittest import TestCase
from . import check as c


class Verify(TestCase):
    def test_polygon(self):
        for a,b,u,v in product(range(4),repeat=4):
            if u<=a<=b and u<=v<=b:
                for p,r in product(range(-2,3),repeat=2):
                    optimum=min((x-y)*p+y*r for x in range(a,b+1) for y in range(u,v+1) if y<=x)
                    self.assertEqual(optimum,c.lower([a,b],[u,v],p,r))

    def test_power(self):
        low,high=c.masses(4096,4096,[0,1],(Q(1),Q(1),Q(0)))
        self.assertEqual((low,high),(1,1))
        self.assertEqual(c.masses(4096,c.OFF,[0,1],(Q(1),Q(1),Q(0))),[0,0])
