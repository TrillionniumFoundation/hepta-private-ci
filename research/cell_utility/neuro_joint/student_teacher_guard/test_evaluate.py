from fractions import Fraction as F
from unittest import TestCase

from . import evaluate as e


class Evaluation(TestCase):
    def test_group_ambiguity(self):
        score = e.Score()
        a = [28,28,0,0]
        score.update([3,-1,0,0],[3,-1,0,0],["a","b","a","b"],[(0,1),(2,3)],a)
        first = score.report(F(-1))
        self.assertEqual(first["mixed_harm"],1)
        self.assertEqual(first["false_panels"],0)
        self.assertEqual(first["owners"]["worse"],1)
        self.assertEqual(first["vs_always_zero"]["2048"],"1023")
        score.update([1,-1,0,0],[1,-1,0,0],["a","b","a","b"],[(0,1),(2,3)],a)
        second = score.report(F(0))
        self.assertEqual(second["false_panels"],1)
        self.assertEqual(second["nonpositive_switches"],1)
        self.assertEqual(second["groups"]["worse"],0)
        self.assertEqual(second["owners"]["average"],"1/4")

    def test_constancy(self):
        with self.assertRaises(ValueError):
            e.Score().update([0,1],[0,1],["a","b"],[(0,1)],[0,28])

    def test_exposed_synthetic_source(self):
        # A toy sampled law validates the label-free interface without opening fresh data.
        specs = e.panel.cohort("sandbox",e.panel.VARIED,1)
        self.assertEqual(len(specs),48)
        self.assertEqual(len(set(x[0] for x in specs)),48)
