from collections import defaultdict
from fractions import Fraction as F
from itertools import product as powers
import json
from math import comb,prod
import unittest
from .overlap import rectangle,pmf
from .twenty import feasible,gate,HERE,B,bounded_count


class Evidence(unittest.TestCase):
    def test_rectangle(self):
        v=[2,4,3,1,5,1]
        for k in (2,3,4):
            for l,u,s in ((0,3,2),(1,4,2),(0,4,1),(1,2,1)):
                target=[0]*(k*(u+s-1-l)+1)
                for x in powers(range(len(v)),repeat=k):
                    if l<=min(x)<l+s and u<=max(x)<u+s:
                        target[sum(x)-k*l]+=prod(v[i] for i in x)
                self.assertEqual(rectangle(v,k,4,l,u,s),target)

    def test_pmf(self):
        for p in (F(7,9),F(1,5)):
            for n in range(1,13):
                bins=pmf(n,p,1<<32)
                for k,x in enumerate(bins):
                    mass=comb(n,k)*p**k*(1-p)**(n-k)
                    self.assertLessEqual(F(x,1<<32),mass)
                    self.assertLess(mass-F(x,1<<32),F(2,1<<32))

    def test_averaged_ties(self):
        # Four ordered reports, two retained in the core. Independently enumerate
        # the trimmed law after sorting. Ties in this discrete check need no jitter.
        for masses in ([1,3,2],[2,1,5],[1,1,1]):
            p=[F(m,sum(masses)) for m in masses]
            actual=defaultdict(F)
            for x in powers(range(3),repeat=4):
                a,b,c,d=sorted(x)
                prob=prod(p[i] for i in x)
                actual[c,d]+=prob*F(2,3)
                actual[b,d]+=prob*F(1,3)
            for i,j in actual:
                f=sum(p[:i])
                if i==j:
                    g=f*f+f*p[i]+p[i]**2/4
                else:
                    g=(f+p[i]/2)*(sum(p[:j])+p[j]/2)
                ref=(2 if i<j else 1)*p[i]*p[j]*comb(4,2)*F(2,3)*g
                self.assertEqual(actual[i,j],ref)

    def test_bounds(self):
        data=json.loads((HERE/"twenty.json").read_bytes())
        self.assertEqual(data["sufficient"],feasible())
        x=data["necessary"]
        num=sum(comb(16,j)*v for j,a,b,v in x["rows"])
        density=F(102*num,1<<116)
        self.assertEqual(density,F(x["density"]))
        self.assertEqual(density-F(31,1000),F(x["miss"]))
        self.assertGreater(F(x["miss"]),F(1,20))
        for r in json.loads((HERE/"overlap.json").read_bytes())["scenarios"]:
            value=F(r["numerator"],r["denominator"])-F(r["weight"],1000)
            self.assertEqual(r["miss"],int(value*10**21))
            self.assertGreater(value,F(1,20))

    def test_extremes(self):
        self.assertEqual([bounded_count(j) for j in (0,3601,3602,3646,3647,B)],[0,0,1,45,46,46])
        for bad in [(0,0),(8,B),(0,B-8),(8,8)]:
            x=[(7,3638)]*19+[bad]
            for j in range(21):
                y=x[:j]+x[j+1:]
                self.assertEqual(gate(y),1)
                self.assertEqual(gate([(8-a,B-b) for a,b in y]),-1)
        self.assertEqual(gate([(4,B//2)]*19+[(8,B)]),0)
        self.assertEqual(gate([(7,3623)]*20),0)
        self.assertEqual(gate([(7,3623)]*10+[(7,3624)]*10),1)
        self.assertRaises(ValueError,gate,[(8,B)]*18)
        self.assertRaises(ValueError,gate,[(8,B)]*19+[(0,B)])
        self.assertRaises(ValueError,gate,[(7,True)]*20)
