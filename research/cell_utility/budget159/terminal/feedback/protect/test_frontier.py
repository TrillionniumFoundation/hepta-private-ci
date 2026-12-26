from fractions import Fraction as F
from itertools import product
from random import Random
import unittest
from .frontier import value,retained,pointwise,couple


def enumerate_vertices(gains):
    # With a single resource constraint at most one coordinate need be interior.
    best=F()
    for p in product((0,1),repeat=len(gains)):
        u,v=value(gains,p)
        if u>=0:
            best=max(best,v)
        for j,(a,b) in enumerate(gains):
            if a:
                y=p[j]-u/a
                if 0<y<1:
                    best=max(best,v+b*(y-p[j]))
    return best


class TransferTests(unittest.TestCase):
    def test_optimal(self):
        rng=Random(519)
        for n in range(1,7):
            for _ in range(30):
                gains=[(F(rng.randrange(-3,4),7),F(rng.randrange(-5,6),3)) for j in range(n)]
                p,r,d=retained(gains)
                self.assertEqual(value(gains,p)[1],enumerate_vertices(gains))
                self.assertLessEqual(sum(0<x<1 for x in p),1)
                self.assertTrue(all(x in (0,1) for x in r))
                self.assertGreaterEqual(min(value(gains,r)),0)
                self.assertGreaterEqual(min(value(gains,pointwise(gains))),0)

    def test_fractional(self):
        g=[(1,-1),(-2,4)]
        p,r,d=retained(g)
        self.assertEqual(p,[1,F(1,2)])
        self.assertEqual(r,[0,0])
        self.assertEqual(d,2)
        self.assertEqual(value(g,p),(0,1))
        with self.assertRaises(ValueError):
            retained([(1.,2.)])

    def test_support(self):
        a={0:(F(1),F(0),F(1))}
        b={1:(F(1),F(0),F(0))}
        self.assertEqual(couple(3,[4,5],a,b),{(3,0):(2,0),(3,1):(0,2)})
        self.assertEqual(pointwise([(2,0),(0,2),(0,0),(-1,1)]),[1,1,0,0])
