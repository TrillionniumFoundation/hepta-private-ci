from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from .mass_interval import region,contains,sweep


class Intervals(TestCase):
    def test_point(self):
        # Target 0 wins only at 1. The other two each win one open side.
        rs = [region([0,1,-1],[0,-1,1],i) for i in range(3)]
        self.assertEqual(rs[0],(1,True,1,True))
        self.assertEqual(rs[1],(0,True,1,False))
        self.assertEqual(rs[2],(1,False,None,False))
        self.assertEqual(region([0,0],[1,1],1),None)
        self.assertEqual(region([1,0,-1],[-1,0,1],1),None)
        self.assertEqual([tuple(h) for t,j,h in sweep(rs)],[(1,),(1,),(0,),(2,)])

    def test_exhaust(self):
        rows = list(product((-1,0,1),repeat=3))
        examples = [(x,d,y) for x in rows for d in rows for y in range(3)]
        spectra = [region(x,d,y) for x,d,y in examples]
        for t,_,hits in sweep(spectra):
            for i,(x,d,y) in enumerate(examples):
                pick = max(range(3),key=lambda k:x[k]*t.denominator+d[k]*t.numerator)
                self.assertEqual(i in hits,y==pick)
                self.assertEqual(contains(spectra[i],t),y==pick)
