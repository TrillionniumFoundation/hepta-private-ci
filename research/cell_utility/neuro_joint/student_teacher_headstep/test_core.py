import unittest

import numpy as np

from . import core as c


class Monotone(unittest.TestCase):
    def test_open_gap(self):
        # Two equally legal actions start at 1,-3 with slopes -1,1.
        # A disallowed candidate at 0, slope 0 beats both at t=2.
        deficit=np.array([[-1,3]],np.int64)
        lo,hi=c.intervals(deficit,np.array([-1,1]),np.array([0]))
        self.assertEqual(c.complement(lo,hi,[5]).tolist(),[[0,3]])
        self.assertEqual(c.complement(lo,hi,[2]).tolist(),[[0,-1]])

    def test_stationary(self):
        lo,hi=c.intervals(np.array([[1],[0]]),np.array([0]),np.array([0]))
        self.assertEqual(c.complement(lo,hi,[100,100]).tolist(),[[-1,-1],[0,0]])

    def test_enumerate(self):
        rng=np.random.default_rng(33)
        for _ in range(100):
            deficits=rng.integers(-8,9,size=(4,6))
            slopes=rng.integers(-4,5,size=6)
            lo,hi=c.intervals(deficits,slopes,np.array([0,2,5]))
            observed=c.complement(lo,hi,[8]*4)
            for row,(first,last) in enumerate(observed):
                valid=[]
                for j in range(9):
                    ok=j*slopes>=deficits[row]
                    valid.append(ok[:2].any() and ok[2:5].any() and ok[5])
                self.assertEqual(first,next((i for i,z in enumerate(valid) if z),-1))
                self.assertEqual(last,next((i for i in range(9) if all(valid[i:])),-1))
