from fractions import Fraction as F
import unittest

from . import score as s


class Pricing(unittest.TestCase):
    def test_open(self):
        a = s.interval([(F(1),F(-2)),(F(-1),F(5)),(F(0),F(1))])
        self.assertEqual(a,dict(lower="1/5",inclusive=False,strict_upper="1/2"))
        self.assertIsNone(s.interval([(F(1),F(-2)),(F(-1),F(2))]))
        self.assertIsNone(s.interval([(F(0),F(0))]))
        self.assertIsNone(s.interval([(F(0),F(-1))]))
        self.assertEqual(s.interval([(F(1),F(0))]),dict(
            lower="0",inclusive=True,strict_upper=None))

    def test_dominated(self):
        b = dict(account=[F(1)],alerts=F(1),cost=F(1),brier=F(1),recall=F(1))
        table = {ref:b for ref in s.CONTROLS}
        table[s.PRIMARY] = dict(account=[F(0)],alerts=F(1),cost=F(0),brier=F(1),recall=F(1))
        self.assertTrue(s.judge(table,b)[0]["passed"])
        table["2/gpt"] = table[s.PRIMARY]
        self.assertFalse(s.judge(table,b)[0]["passed"])
