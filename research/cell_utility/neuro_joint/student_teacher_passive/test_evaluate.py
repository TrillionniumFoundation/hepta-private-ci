from fractions import Fraction as F
from unittest import TestCase

from . import evaluate as e


class Price(TestCase):
    def test_cost(self):
        event = dict(ok=F(1,2),bill=F(3,2))
        worse = dict(ok=F(1,3),bill=F(5,2))
        self.assertEqual(e.fee(event,event),0)
        self.assertEqual(e.fee(worse,event),F(1,100)+F(1,6))

    def test_interpolation(self):
        self.assertEqual(e.interpolate((0,2),(1,1),F(1,4)),(F(1,4),F(7,4)))
        self.assertRaises(ValueError,e.interpolate,(0,),(1,1),F(1,2))

    def test_cost_limit(self):
        before = dict(short=F(0),long=F(5))
        after = dict(short=F(-1),long=F(7))
        self.assertEqual(e.breakeven(after,before),dict(short="-0.007812500000",long="0.015625000000"))
