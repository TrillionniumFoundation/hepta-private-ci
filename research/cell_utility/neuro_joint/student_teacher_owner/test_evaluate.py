from fractions import Fraction as F
from unittest import TestCase

from . import evaluate as e


class Evaluation(TestCase):
    def test_unobserved_cells(self):
        for n in (1,8,16):
            for mode in e.p.MODES:
                for radius in e.p.RADII:
                    law = e.p.probabilities(F(1,3),mode)
                    result = e.p.solve(n,mode,radius)
                    strict,tie = e.mass(law,result.cutoff,n,mode,radius)
                    self.assertEqual((strict,strict+result.weight*tie),result.apply(law))

    def test_injury(self):
        rows = [(F(1,100),F(1,2))]*45+[(-F(2,100),F(1,3)),(-F(1,100),F(1,2)),(F(0),F(1,4))]
        stats = e.accounting(rows,F(1))
        self.assertEqual(stats["any_wrong"],F(3,4))
        self.assertEqual(stats["any_injury"],F(2,3))
        self.assertEqual(stats["injured"],F(5,6))
        self.assertEqual(stats["hidden_harm"],1)
        self.assertEqual(stats["short"],2048*stats["gain"]-1)
        self.assertEqual(stats["worst"],-F(1,150))
        self.assertEqual(e.aggregate([stats])[0]["max_wrong"],F(1,2))

    def test_anchor(self):
        self.assertEqual(e.p.RISK*48,F(1,20))
        self.assertEqual(e.p.RISK*48,e.g.p.ALPHA)
