from fractions import Fraction as F
from itertools import combinations
import unittest
import numpy as np
from .minimum import active
from .proof import certify


def brute(a,b):
    vals = [np.zeros(a.shape[1])]
    for i in range(1,a.shape[1]+1):
        for s in combinations(range(len(b)),i):
            h = a[list(s)]
            vals.append(np.linalg.lstsq(h,b[list(s)],rcond=None)[0])
    return min(float(row@row) for row in vals if (a@row>=b-1.e-9).all())


class MinimumTests(unittest.TestCase):
    def test_face(self):
        rng = np.random.default_rng(38222)
        exits = 0
        for j in range(32):
            a = rng.normal(size=(8,3))
            b = a@rng.normal(size=3)-rng.uniform(.1,1.,8)
            x,lam,m = active(a,b)
            self.assertAlmostEqual(x@x,brute(a,b),places=6)
            self.assertTrue(np.all(lam>=0))
            exits += int(m>np.count_nonzero(lam))
            result = certify(a,b,lam,np.zeros_like(x).tobytes(),x.tobytes(),10)
            self.assertLessEqual(F(result["gap"]),F(1,10**7))
        self.assertGreater(exits,0)

    def test_budget_and_exact_signs(self):
        orig = np.zeros(2).tobytes()
        def check(v,y=1.,r=1):
            return certify(np.array([[1.,0.]]),np.ones(1),np.array([y]),orig,
                           np.array([v,0.]).tobytes(),r)
        self.assertEqual(check(1.)["gap"],"0")
        for args in ((np.nextafter(1.,0.),),(np.nextafter(1.,2.),),(1.,-1.),(1.,0.)):
            with self.assertRaises(ValueError):
                check(*args)

    def test_dependent(self):
        with self.assertRaises(ArithmeticError):
            active(np.array([[1.],[-1.]]),np.ones(2))
