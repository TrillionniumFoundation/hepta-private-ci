import unittest
from fractions import Fraction as F

from . import regret as q


class UnknownMix(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(q.solve(F(0),F(0),True),["1","0","0","1","0"])

    def test_price(self):
        self.assertEqual(q.solve(F(1,10),F(1,50),False),["25/26","1/26","0","43/52","9/832"])
        self.assertEqual(q.solve(F(1,10),F(1,50),True),["50/57","7/57","0","43/57","7/456"])

    def test_decline(self):
        self.assertEqual(q.solve(F(1,2),F(1),True),["0","1/2","1/2","1/2","1/32"])
