import unittest
from fractions import Fraction as F
from itertools import combinations,product

from .joint import balance,limit,passes


class Joint(unittest.TestCase):
    def test_endpoints_against_vertices(self):
        points = (-2,0,1)
        for keys in combinations(product(points,repeat=2),4):
            law = {k:F(1+i,10) for i,k in enumerate(keys)}
            b = limit(law)
            for g in (1,F(3,2),2,5):
                ok = True
                for w in product((1,g),repeat=4):
                    for t in points:
                        diff = sum((max(0,t-x)-max(0,t-y))*v*law[x,y] for (x,y),v in zip(keys,w))
                        ok &= diff>=0
                self.assertEqual(ok,passes(b,g))

    def test_boundary(self):
        self.assertIsNone(limit({(0,1):F(1)}))
        self.assertIsNone(limit({(0,0):F(1)}))
        self.assertEqual(limit({(0,1):F(2,3),(1,0):F(1,3)}),2)
        self.assertEqual(limit({(0,-1):F(1,8),(0,1):F(7,8)}),0)

    def test_minimal_reconciliation(self):
        for p,q in product((F(),F(1,3),F(1,2),F(1)),repeat=2):
            r,gap = balance({(1,True):p,(-1,False):1-p},(5,0),F(1),q)
            self.assertEqual(gap,abs(p-q))
            self.assertEqual(sum(v for (x,y),v in r.items() if x!=y),abs(p-q))
            self.assertEqual(sum(v for (x,y),v in r.items() if x==1),p)
            self.assertEqual(sum(v for (x,y),v in r.items() if y==1),q)
            self.assertEqual(min(r[1,-1],r[-1,1]),0)
            r,_ = balance({(1,True):p,(-1,False):1-p},(0,F(1,2)),F(1),q)
            self.assertEqual({y for (x,y) in r},{-F(1,2)})
