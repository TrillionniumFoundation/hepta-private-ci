from fractions import Fraction as Q
from unittest import TestCase

from . import dynamic as d

g=d.g


class Exact(TestCase):
    def test_location(self):
        k,m=g.lattice(16)
        for i in range(-2*k,2*k):
            for v,expected in ((m[i],i),((m[i]+m[i+1])/2,i),((m[i]+m[i+1]*2)/3,i+1)):
                self.assertEqual(g.locate(v.numerator,v.denominator,k,m),(i,expected))
        self.assertEqual(g.locate(1,10**100,k,m),(-2*k-1,-2*k))
        self.assertEqual(g.locate(10**100,1,k,m),(2*k,2*k))

    def test_multiply(self):
        a=[0,0,1,2444,55,1<<117,0,1]
        b=[1,19,4,9,11,2<<81,0]
        result=[0]*(len(a)+len(b)-1)
        for i,v in enumerate(a):
            for j,w in enumerate(b):
                result[i+j]+=v*w
        self.assertEqual(result,d.mul(a,b))
        self.assertEqual(d.mul([0,0],[0,0]),[0,0,0])
        self.assertEqual(d.mul([0,0],[1<<153]),[0,0])

    def test_no_information(self):
        model=g.projection([[9,18,36]]*4,16)
        actions,value=d.optimize(model)
        self.assertEqual(value,0)
        weights=d.rates(model["masses"][0],model["total"])
        result=d.summary(d.trace(actions,model["k"],[weights]*g.M),Q(0))
        self.assertEqual(result["declare"],(0,0))
        self.assertEqual(result["sent"],(0,0))

    def test_extreme(self):
        high=10**30
        first=[high,1]
        second=first[::-1]
        model=g.projection([first,first,second,second],16)
        policy,value=d.optimize(model)
        self.assertGreater(value,Q(619,10))
        scores=[]
        for index in (0,2):
            row=d.rates(model["masses"][index],high+1)
            result=d.summary(d.trace(policy,model["k"],[row]*16),Q(0))
            scores.append(result)
        actual=scores[0]["active"][0]-scores[1]["sent"][1]
        self.assertLessEqual(actual,value)
        self.assertGreater(actual,Q(619,10))
