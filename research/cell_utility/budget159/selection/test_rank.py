from fractions import Fraction as F
from itertools import permutations
from unittest import TestCase
from .rank import choose


def point(value,n):
    return dict(mean=F(value),payoff={F(value):F(1)},calls=F(n))


class Score:
    @staticmethod
    def metrics(payoff,calls,rate):
        x = next(iter(payoff))
        return {"J":x+x/4-calls/100}


class Rank(TestCase):
    def test_greatest(self):
        pmf = {0:point(-1,3),1:point(0,2),2:point(0,1)}
        for order in permutations([0,1,2,1]):
            pick,n = choose(0,order,pmf,Score)
            self.assertEqual(pick,2)
            self.assertTrue(n["greatest"] and n["multiple"])
            self.assertEqual(n["distinct"],2)

    def test_front(self):
        p = {0:point(-1,3),2:point(0,3),1:point(F(-1,125),2)}
        x,n = choose(0,[2,1],p,Score)
        self.assertEqual(x,1)
        self.assertEqual(n["incomparable"],1)
        self.assertEqual(choose(0,[0]*8,p,Score)[0],0)
        with self.assertRaises(ValueError):
            choose(1,[0],p,Score)
