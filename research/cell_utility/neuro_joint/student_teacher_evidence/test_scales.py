from fractions import Fraction as F
from random import Random
from unittest import TestCase

from . import scales as s


class Scales(TestCase):
    def test_rational_series(self):
        for value in (*s.a.FACTORS,F(2),F(1,2)):
            lo,hi = s.enclosure(value)
            double,upper = s.enclosure(value,96)
            self.assertLessEqual(lo,double)
            self.assertGreaterEqual(hi,upper)
            self.assertLess(hi-lo,F(1,2**64))
        self.assertEqual(s.enclosure(F(1)),(0,0))

    def test_limits(self):
        for bits in s.SCALES:
            scale = s.create(bits)
            self.assertGreaterEqual(min(scale.bias),0)
            self.assertLessEqual(max(scale.bias)*512+512,s.U64)
            self.assertLess(scale.threshold+512*scale.unit,s.U64)
            self.assertEqual(scale.down[-2],0)
        self.assertRaises(ArithmeticError,s.create,55)
        self.assertGreater(max(s.create(54).bias)*512,2**63-1)

    def test_direct(self):
        rng = Random(29)
        for bits in s.SCALES:
            scale = s.create(bits)
            for _ in range(128):
                counts = tuple(rng.randrange(61) for _ in range(7))
                score = sum(a*b for a,b in zip(counts,scale.bias,strict=True))
                yes = scale.exact(counts)
                mark = scale.classify(score,sum(counts))
                self.assertIn(mark,(s.RECHECK,int(yes)))
