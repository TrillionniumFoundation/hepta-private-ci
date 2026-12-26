"""Exhaust all disjoint-block outcomes on small families."""
from fractions import Fraction as F
from itertools import product
from math import comb
import json
from pathlib import Path
import unittest
import numpy as np
from .coefficients import entries,mul,UNIT
from .simultaneous import union,Q,D


def brute(m,b,q,k,fail):
    total=F()
    for xs in product(range(b+1),repeat=m):
        if any(((sum(xs)-x<k)==fail) for x in xs):
            weight=F(1)
            for x in xs:
                weight*=comb(b,x)*q**x*(1-q)**(b-x)
            total+=weight
    return total


class Simultaneous(unittest.TestCase):
    def test_bounds(self):
        for m,b in ((2,3),(3,2),(3,4),(4,2)):
            for q in (F(1,2),F(4,5),Q):
                for fail in (True,False):
                    cuts=range(1,(m-1)*b+1)
                    out=entries(m,b,q,cuts,fail)
                    for k,z in zip(cuts,out,strict=True):
                        truth=brute(m,b,q,k,fail)
                        for a,c in (z,union(m,b,k,q,fail)):
                            self.assertLessEqual(a,truth)
                            self.assertGreaterEqual(c,truth)

    def test_limbs(self):
        rng=np.random.default_rng(1999)
        for n,m in [(7,8),(23,59),(61,128)]:
            a,b=[rng.integers(0,UNIT+1,size=h,dtype=np.int64) for h in (n,m)]
            a[0]=b[0]=UNIT
            r=[0]*(n+m-1)
            for i,x in enumerate(a):
                for j,y in enumerate(b):
                    r[i+j]+=int(x)*int(y)
            self.assertEqual(mul(a,b).tolist(),[v//UNIT for v in r])

    def test_classification(self):
        rows=json.loads(Path(__file__).with_name("thresholds.json").read_bytes())
        for z in rows['excluded'].values():
            self.assertGreater(z["false"][0],D//1000)
            self.assertGreater(z["miss_if_raised"][0],D//20)
        valid=[z for z in rows["thresholds"] if z.get("false_upper",D)<=D//1000
               and z.get("power_lower",0)>=D*19//20]
        self.assertEqual([(z["k"],z["full"]) for z in valid],[(50757,54383),(50758,54384)])
