from fractions import Fraction as Q
from unittest import TestCase
from . import check as c


class Convex(TestCase):
    def test_isolated(self):
        variants=[[-1,2],[0,0],[-2,4]]
        self.assertEqual(c.knot(variants,Q(1,2)),(0,0))
        self.assertEqual(c.knot(variants,Q(3,4)),(2,4))
        self.assertEqual(c.first(variants,range(3)),["1/2","M0"])

    def test_labels(self):
        self.assertEqual(c.label(2396),"T535")
        self.assertEqual(c.label(256),"T-1605")
        self.assertEqual(c.label(255),"M255")
