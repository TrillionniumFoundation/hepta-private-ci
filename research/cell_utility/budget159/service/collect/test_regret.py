from fractions import Fraction as F
import unittest
from .regret import M,B,report,first_stop,errors,tail,FULL
from .protocol import FULL_START,PREFIX


class Cost(unittest.TestCase):
    def test_short_histories(self):
        p=FULL
        prob={0:F(1)}
        total=F()
        for t in range(120):
            total+=sum(v if j<0 else v/2 if j==0 else 0 for j,v in prob.items())
            z={}
            for j,x in prob.items():
                for step,w in ((1,p),(-1,1-p)):
                    z[j+step]=z.get(j+step,0)+x*w
            prob=z
        self.assertTrue(0<errors(p)-total<F(1,10**20))
        self.assertEqual(sum(w for j,w in prob.items() if abs(j)<2*FULL_START-M*PREFIX),first_stop(p))

    def test_null(self):
        self.assertEqual(first_stop(FULL),first_stop(1-FULL))
        self.assertGreater(first_stop(F(1,2)),F(9999999,10**7))
        results=report()
        self.assertGreater(results["informative"]["net_lower"],3255)
        self.assertLess(results["fair"]["net_lower"],-331)
        r=results["repeated_one_bit"]
        self.assertGreater(r["false_any"],.007)
        self.assertGreater(r["at_q_any"],.5)
        self.assertLess(r["false_full"],.001)
