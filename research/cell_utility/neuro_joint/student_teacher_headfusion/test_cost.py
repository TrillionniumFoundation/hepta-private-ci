from fractions import Fraction
import unittest

from . import cost as p


class Cost(unittest.TestCase):
    def test_inequality(self):
        for delta,cost,answer in [(0,-1,"(0,inf)"),(0,0,"empty"),(1,0,"all"),(1,2,"[0,1/2)"),
                                    (1,-1,"all"),(-1,2,"empty"),(-1,-2,"(1/2,inf)")]:
            self.assertEqual(p.interval(Fraction(delta),cost),answer)
