import unittest
from fractions import Fraction as F

from . import price as p


class Pricing(unittest.TestCase):
    def test_error(self):
        self.assertEqual(p.price(F(1,2),F(1,10),F(1,50)),[F(3,16),F(17,800),F(29,1600)])

    def test_saturate(self):
        self.assertEqual(p.price(F(2,5),F(3,10),F(0))[1:],[F(1,160),0])

    def test_exit(self):
        self.assertEqual(p.price(F(1),F(1,10),F(0)),[F(1,4),0,0])
