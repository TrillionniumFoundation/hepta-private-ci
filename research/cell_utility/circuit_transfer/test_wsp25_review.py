from fractions import Fraction as Q
from itertools import product
import unittest

from wsp25_review import crossing, display, mixtures, value


class Wsp25(unittest.TestCase):
    def test_outward(self):
        for n in range(-10,11):
            t=Q(n,7)
            lo,hi=display((t,t))
            self.assertLessEqual(lo,t*10**12)
            self.assertGreaterEqual(hi,t*10**12)
            self.assertLessEqual(hi-lo,1)

    def test_price_interval(self):
        for m in range(-5,6):
            d=dict(mean=(Q(m),Q(m+1)),risk=(Q(1),Q(2)),calls=(Q(2),Q(4)))
            a,b=crossing(d)
            for x,y,z in product(d["mean"],d["risk"],d["calls"]):
                root=-(x+y/4)/z
                self.assertTrue(a<=root<=b)
                self.assertLess(x+y/4+(a-1)*z,0)
                self.assertGreater(x+y/4+(b+1)*z,0)
            self.assertEqual(value(d,1),(m+Q(1,4)+Q(1,50),m+1+Q(1,2)+Q(1,25)))

    def test_mixture_penalty(self):
        # Two degenerate laws with equal mass. For a 5% tail, pooled risk is the maximum loss.
        t=lambda a:(Q(a),Q(a))
        rows={}
        diff={}
        for group,p,c in (("iid",0,0),("ood",2,4),("pooled",2,4)):
            for who,r in (("e6",p),("candidate",c)):
                mean= -r if group!="pooled" else -Q(r,2)
                rows[group,"learned",who]=dict(mean=t(mean),risk=t(r),calls=t(0))
            delta=rows[group,"learned","candidate"]["mean"][0]-rows[group,"learned","e6"]["mean"][0]
            diff[group,"learned"]=dict(J=t(delta-Q(c-p,4)))
        self.assertEqual(mixtures(rows,diff,"learned")["overstatement"],[250000000000]*2)
        rows["pooled","learned","candidate"]["mean"]=t(7)
        with self.assertRaisesRegex(ValueError,"linear component"):
            mixtures(rows,diff,"learned")
