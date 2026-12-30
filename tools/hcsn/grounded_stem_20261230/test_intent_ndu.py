import unittest,json
from fractions import Fraction as F
from math import sqrt
from . import intent_ndu as e


class NDU(unittest.TestCase):
    def test_exact(self):
        for d in range(1,11):
            for i in range(30):
                x=F(i,d)
                lo,hi=e.root(x)
                self.assertTrue(lo**2<=x<hi**2 and hi-lo==1/F(e.S))

    def test_distribution(self):
        for a in range(5):
            for b in range(5-a):
                p=(F(a,4),F(b,4))
                for i in range(9):
                    k=F(i,8)
                    mu,v=e.stats(p,k)
                    losses=[F(1)]*a+[k]*b+[F(0)]*(4-a-b)
                    self.assertEqual(mu,sum(losses)/4)
                    self.assertEqual(v,sum((l-mu)**2 for l in losses)/4)
                    for beta in (F(0),F(1,2),F(1)):
                        x,y=e.derivative(p,k,k,beta)
                        slope=float(p[1])*(1+float(beta*(k-mu))/sqrt(1+float(v)))/2
                        self.assertLessEqual(float(x)-1e-15,slope)
                        self.assertLessEqual(slope,float(y)+1e-15)

    def test_sources(self):
        got=e.run()
        self.assertEqual(got,json.loads((e.HERE/"intent_ndu_results.json").read_bytes()))
        self.assertEqual(got["panel"]["same_source"]["roots"]["0"],[390625000000]*2)
        self.assertTrue(got["panel"]["same_source"]["tests"]["1/2"]["delta"][0]>0)
        self.assertTrue(got["panel"]["dev"]["tests"]["1/2"]["delta"][1]<0)
        self.assertTrue(got["panel"]["new_source"]["tests"]["0"]["delta"][1]<0)

    def test_order(self):
        for i in range(1,12):
            x=(F(i,24),F(12-i,24))
            for j in range(1,10):
                y=(x[0]/2,x[1]/2)
                self.assertTrue(e.diff(x,y,F(j,10),F(j,10))[1]<0)
