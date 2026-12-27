from fractions import Fraction as F
import unittest
from collections import Counter
from .opportunities import change, sweep


class TestBound(unittest.TestCase):
    def test_counts(self):
        for n in range(1,13):
            for k in range(n+1):
                for m in range(1,n+1):
                    for j in range(max(0,k-n+m),min(k,m)+1):
                        pure,price=change((n,k),(m,j))
                        self.assertGreaterEqual(pure,0)
                        self.assertEqual(price,int(F(j,m)>F(1,5))-int(F(k,n)>F(1,5)))
                        if j*n==k*m:
                            self.assertEqual((pure,price),(0,0))

    def test_endpoint(self):
        grid=sorted(set(F(k,n) for n in range(1,12) for k in range(n+1)))
        weights=Counter({(a,b):(i+2*j)%7+1 for i,a in enumerate(grid) for j,b in enumerate(grid)})
        scores=[]
        for q in grid:
            ups=sum(n for (a,b),n in weights.items() if a>=q>b)
            downs=sum(n for (a,b),n in weights.items() if b>=q>a)
            scores.append((ups+downs,4*ups+downs,ups+4*downs))
        self.assertEqual(sweep(weights),tuple(map(max,zip(*scores))))
        self.assertEqual(sweep({}),(0,0,0))
