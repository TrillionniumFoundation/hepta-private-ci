from fractions import Fraction as F
from unittest import TestCase

from . import full as x


class TestCharges(TestCase):
    def test_repeated(self):
        self.assertEqual(x.scenarios(3)["reopen"],(6*x.t.MOVE,3))
        self.assertEqual(x.radius("continuous",F(1,5),6,4),F(1,5))
        self.assertEqual(x.radius("window",F(1,5),6,4),F(1,6))
        self.assertEqual(x.radius("window",F(1,4),6,4),F(1,4))
        self.assertEqual(x.radius("per_block",F(1,4),6,4),F(1,6))

    def test_cut(self):
        mock=[(-3,10,None,None)]
        cut=x.cut(mock,2,1,6)
        self.assertEqual(cut["continuous"],"1/4")
        self.assertEqual(cut["window"],"1/4")
        self.assertEqual(cut["per_block"],"1/3")
