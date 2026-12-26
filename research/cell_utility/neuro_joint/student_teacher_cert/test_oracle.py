from fractions import Fraction as F
from unittest import TestCase

from . import oracle as o


class TestExact(TestCase):
    def test_tie(self):
        self.assertEqual(o.tie(1)["rounded"],[6076,0])
        self.assertEqual(o.tie(3)["rounded"],[18230,-2])

    def test_adjacent(self):
        for sign in (-1,1):
            a,d=2761,12153+sign
            z=o.solve([[a,1],[1,d]],[1,0])
            self.assertEqual(z[1],-F(o.Q,2*o.Q+sign*a))
            self.assertEqual(round(z[1]),0 if sign>0 else -1)
