from fractions import Fraction as F
import unittest

from main18 import assess
from terminal_box import decision,utility,value


class Terminal(unittest.TestCase):
    def test_endpoints(self):
        self.assertEqual(decision(3,4,-2,2,3,8),0)
        self.assertEqual(decision(3,4,-8,2,3,8),6)
        self.assertEqual(decision(4,4,-24,24,3,8),0)
        self.assertEqual(decision(4,8,-24,24,1,8),0)
        self.assertEqual(decision(0,0,0,0,3,8),4)
        self.assertEqual(decision(6,6,0,0,3,7),0)
        self.assertEqual(decision(7,7,0,0,3,7),5)

    def test_grid(self):
        self.assertEqual(assess(4)["total"],4*15*325)
        for p in range(18):
            for x in range(-51,52):
                self.assertEqual(utility(F(p,17),F(x,17)),F(value(p,x,17),289))

    def test_invalid(self):
        for case in ((1,0,0,0,3),(0,8193,0,1,0),(0,1,0,-1,2),
                     (0,1,0,24577,1),(0,0,0,0,4),(False,0,0,0,0)):
            with self.assertRaises(ValueError):
                decision(*case)
