from fractions import Fraction as Q
from unittest import TestCase

from . import train as t


class Search(TestCase):
    def test_second_budget(self):
        levels=dict(hidden=40,independent=3,sizes=8,one=42)
        band={k:[v*10**13]*2 for k,v in levels.items()}
        best=t.propose(band)
        self.assertIsNotNone(best)
        score,risk=t.rule(best["policy"],band)
        self.assertGreater(score,0)
        self.assertLessEqual(risk,Q(1,20))
        t.coverage(best)

    def test_incumbent(self):
        initial=t.incumbent()
        self.assertTrue(initial["score"]>45)
        self.assertEqual(len(initial["body"]),2604)
