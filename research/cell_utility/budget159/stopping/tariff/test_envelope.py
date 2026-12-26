from fractions import Fraction as F
from itertools import product
import unittest

from .envelope import hull,certify,value,lines


class Sweep(unittest.TestCase):
    def test_grid(self):
        choices = list(product((F(-2),F(-1,5),F(1)),(F(-2),F(-1),F(-1,2),F(0))))
        for table in product(choices,repeat=3):
            ans = [k for a,b,k in hull(table,6) for _ in range(a,b+1)]
            truth = [max(range(len(table)),key=lambda i:value(table[i],q)) for q in range(7)]
            self.assertEqual(ans,truth)

    def test_intervals(self):
        half = F(1,2)
        lower = [(1,-1),(-half,0)]
        upper = [(1+half/2,-1),(-half/2,0)]
        z = hull(lower,5)
        self.assertEqual(z,[(0,1,0),(2,5,1)])
        self.assertEqual([r["minimum"] for r in certify(z,lower,upper,5)],["1/4","1/4"])
        for bad in ([z[0]],[(0,1,0),(3,5,1)],[(0,2,0),(3,5,1)]):
            with self.assertRaises(ValueError):
                certify(bad,lower,upper,5)
        with self.assertRaises(ValueError):
            certify(z,lower,[(F(3,2),-1),(-half/2,0)],5)
        tied = [(0,0),(0,0)]
        with self.assertRaises(ValueError):
            certify(hull(tied,2),tied,tied,2)

    def test_enclosures(self):
        x = dict(mean=(F(3),F(4)),pooled_CVaR95=(F(1),F(2)),calls=(F(2),F(3)))
        a,b = lines({0:x})
        self.assertEqual(value(a[0],640),F(247,100))
        self.assertEqual(value(b[0],640),F(373,100))
