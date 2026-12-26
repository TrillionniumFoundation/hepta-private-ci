from fractions import Fraction as F
from itertools import product
import unittest
from .risk import moments,LEVELS,FULL,risk,cantelli
from .twenty import HERE
from ...support import counts,margin
import json


class Oracle(unittest.TestCase):
    def test_renewal(self):
        for level in LEVELS:
            rows=[(c,f,m) for c,f,m in counts() if margin(c,f,level)>0]
            pos,neg,rate,fail=moments(level)
            base=sum(m for c,f,m in rows)*100
            self.assertEqual(F(sum(m*f for c,f,m in rows),base),fail)
            for good,(a,b) in enumerate((neg,pos)):
                # Recursion at first paid read, with rate conditional on buying.
                mean=square=0
                for c,f,m in rows:
                    z=752-c if good else -4848-6*c
                    delay=-48-6*c
                    mean+=m*((100-f)*z+f*(delay+a))
                    square+=m*((100-f)*z*z+f*((delay+a)**2+b))
                self.assertEqual(a,mean/base)
                self.assertEqual(b,square/base-a*a)

    def test_sign(self):
        for row in product(range(-2,4),repeat=3):
            a=F(sum(row),3)
            b=F(sum(t*t for t in row),3)-a*a
            u,v=cantelli(a,b)
            actual=F(sum(x<0 for x in row),3)
            self.assertLessEqual(u,actual)
            self.assertGreaterEqual(v,actual)

    def test_thresholds(self):
        result=json.loads((HERE/"risk.json").read_bytes())
        self.assertEqual(result["rows"][str(FULL)],risk(FULL))
        self.assertEqual(result["rows"]["7/8"],risk(F(7,8)))
        self.assertGreater(result["rows"][str(FULL)]["any_loss_lower"],7*10**14)
        self.assertLess(result["rows"]["7/8"]["loss_upper_oracle"],2*10**12)
