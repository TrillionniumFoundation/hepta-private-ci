from fractions import Fraction as Q
from unittest import TestCase

from . import evaluate as e


class Scoring(TestCase):
    def test_fee(self):
        self.assertEqual(e.traffic(e.b.POP),0)
        self.assertEqual(e.traffic(e.b.SOLO),0)
        self.assertEqual(e.traffic(e.b.PEER),94)
        self.assertEqual(e.traffic(e.prev.FAST),94)

    def test_forecast(self):
        n = e.a.PRICE
        row = dict(value=[0,n],nearest=[-n,n],arms=[-1,3],gap=[0,2*e.b.RADIUS+1])
        data = e.predicted([row])
        self.assertEqual(Q(data["value"]),Q(1,2))
        self.assertEqual(Q(data["nearest"]),0)
        self.assertEqual(data["allocation"],[1,0,0,0,1,0,0,0])
        self.assertEqual(data["certified"],1)
        row["nearest"] = [1,2]
        self.assertRaises(ArithmeticError,e.predicted,[row])
