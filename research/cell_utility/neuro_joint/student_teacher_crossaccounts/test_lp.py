from fractions import Fraction as F
from itertools import product
import unittest
from . import lp


class Fair(unittest.TestCase):
    def test_degenerate(self):
        rows = [[F(-1),F(2)],[F(-1),F(0)],[F(2),F(-1)]]
        ans = lp.audit(rows,[F(1,3)]*3,True)
        self.assertEqual(ans["mean"],0)
        self.assertEqual(ans["one_account"]["count"],0)

    def test_fractional(self):
        rows = [[F(-1),F(1)],[F(4),F(-1)]]
        w = [F(1,2)]*2
        self.assertEqual(lp.audit(rows,w,True)["mean"],F(3,4))
        self.assertEqual(lp.audit(rows,w,False)["mean"],F(3,2))

    def test_natural(self):
        for a,b,c,d in product(map(F,[-1,0,1]),repeat=4):
            for mixture in (True,False):
                out = lp.audit([[a,b],[c,d]],[F(1,2)]*2,mixture)
                self.assertGreaterEqual(out["mean"],0)
                self.assertLessEqual(out["mean"],out["unrestricted"])

    def test_shocks(self):
        self.assertEqual(lp.sensitivity([2,1,-1])["tv"],F(2,9))
        self.assertEqual(lp.sensitivity([2,1,-1])["contamination"],F(2,5))
        self.assertEqual(lp.sensitivity([2,1,0])["tv"],F(2,3))
        self.assertEqual(lp.sensitivity([0,0])["tv"],0)
        self.assertIsNone(lp.sensitivity([1,1])["tv"])
