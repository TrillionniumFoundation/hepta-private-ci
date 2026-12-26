from fractions import Fraction as F
import unittest
from . import value as v


class Paid(unittest.TestCase):
    def test_reveals(self):
        states=(F(3),F(2),F(1),F(0))
        series=v.path(states,F(1))
        self.assertEqual(next(series),(1,F(3)))
        self.assertEqual(next(series),(2,F(9,2)))
        self.assertLess(list(series)[-1][1],sum(states))

    def test_abort(self):
        x=(F(1,2),F(0),F(0),F(0))
        y=(F(0),)*4
        self.assertEqual(v.compare(x,y,1)["result"],"profitable")
        self.assertEqual(v.compare(x,y,10)["result"],"never")

    def test_known_target(self):
        self.assertFalse(any(v.row((v.HARD,-1,-1,-1))))
        self.assertEqual(v.row((0,0,v.HARD,v.HARD))[0],0)
