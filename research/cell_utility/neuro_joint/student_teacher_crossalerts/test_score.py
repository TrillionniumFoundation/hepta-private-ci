from fractions import Fraction as F
from unittest import TestCase

from . import score as s


class Checks(TestCase):
    def test_fee(self):
        x = {(1,0):5,(1,1):2,(1,2):2,(1,3):1}
        observations = s.context(x,{c:F(n,10) for c,n in x.items()})
        row = s.p.matrix(s.p.parts([((1,0),(1,1),(1,2))]*24))
        score = s.statistics(row,"uniform",0,observations)
        self.assertEqual(score[s.TP],3)
        self.assertEqual(score[s.TT],0)
        self.assertEqual(score[s.MAIN],F(7,10))
        self.assertEqual(score[s.TOP],F(12,10))
        self.assertEqual(score[s.BI],F(2,3))
        report = s.interpreted(score,2,1,10)
        self.assertEqual(report["extra_fp_per_top_gain"],F(7,3))
        self.assertEqual(report["recall4"],1)

    def test_no_positives(self):
        row = s.interpreted([0]*len(s.FIELDS),0,0,4)
        self.assertIsNone(row["recall4"])
        self.assertIsNone(row["recall_transfers4"])

    def test_no_label(self):
        for q in range(25):
            risk = s.p.cell.cell([(5,0)]*q+[(18,1)]*(24-q))
            for x in range(30):
                for prob in s.p.choices(risk,x):
                    self.assertNotEqual(s.p.decide(prob)[0],2)
