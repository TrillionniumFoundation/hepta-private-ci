from fractions import Fraction as Q
from unittest import TestCase

from . import drift as d


class Unknown(TestCase):
    def test_coincident(self):
        policy=d.b.fixed(16,3)
        record=d.exchangeable(policy,Q(1,20))
        self.assertEqual(record["shared"]["declare"],"1/20")
        self.assertEqual(record["example"]["count"],3)
        self.assertEqual(record["example"]["declare"],"4/15")
        self.assertTrue(d.synchronize(policy,Q(1,20))["violation"])

    def test_changes(self):
        rule=d.b.fixed(4,2)
        result=d.measures(rule,d.b.SCALE,0,8)
        self.assertEqual(result["future_fraction"],1)
        self.assertEqual(result["past_fraction"],Q(1,2))
        self.assertEqual(result["term"],1)
        result=d.measures(rule,0,d.b.SCALE,8)
        self.assertEqual(result["term"],0)
