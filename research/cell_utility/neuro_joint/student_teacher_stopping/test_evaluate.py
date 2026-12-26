from fractions import Fraction as Q
from unittest import TestCase

from . import evaluate as e


class Scoring(TestCase):
    def test_window(self):
        stops = [0,33,511,512]*12
        row,values = e.metrics(stops,[Q(1,100)]*len(stops),None)
        self.assertEqual(row["terminal"],12)
        self.assertEqual(row["opportunities"],480*12)
        self.assertEqual(Q(row["within"]),Q(6,5))
        self.assertEqual(values[0],0)
        self.assertEqual(values[-1],0)

    def test_loss(self):
        n = e.m.P
        data,values = e.metrics([42]*n,[Q(-1,100)]*n,[dict(arms=[0]*n,ambiguous=1)])
        self.assertEqual(data["errors"],n)
        self.assertEqual(Q(data["min_score"]),Q(-47,10))
        self.assertEqual(data["ambiguous"],1)
        self.assertEqual(e.price(e.MAIN),0)
        self.assertEqual(e.price(e.SHARE),94)
