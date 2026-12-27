from fractions import Fraction as F
from itertools import product
import unittest
from .count import T,R,lower,forward,strong,BOUND
from .channels import masses


def brute(n,off):
    calls = cost = risk = F(0)
    for path in product((False,True),repeat=n):
        prob = ratio = F(1)
        h = state = 0
        for i,rare in enumerate(path,1):
            use = strong(i,state,off)
            h += int(use)
            if rare:
                state += 4
                prob /= 5
                ratio *= T
            else:
                state += int(use)
                prob *= F(4,5)
                if use:
                    ratio *= R
        calls += h*prob
        cost += prob*(136*n+12*h)
        risk += prob*ratio
    return risk,calls,cost


class Test(unittest.TestCase):
    def test_independent(self):
        for n,off in product(range(1,9),(-30,-12,0,20)):
            x = forward(n,off)
            self.assertEqual((x["risk"],x["strong"],x["spent"]),brute(n,off))

    def test_integer_boundary(self):
        for a in (F(1,20),F(1,100),F(13,17)):
            n = lower(a)
            self.assertLess(BOUND**n,a**15)
            self.assertGreaterEqual(BOUND**(n-1),a**15)

    def test_controls(self):
        for k in (3,29):
            self.assertEqual(forward(k,-10000)["risk"],F(748,755)**k)
            self.assertEqual(forward(k,10000)["risk"],F(741,755)**k)

    def test_channel(self):
        self.assertFalse(masses([[(i,0,0,0) for i in (0,0,1,1,1)]])["match"])
        row = masses([[(i,0,0,0) for i in v] for v in [(0,1,0,0,0),(2,0,0,0,2)]])
        self.assertEqual(row["frequencies"],[(1,4,0),(0,3,2)])
