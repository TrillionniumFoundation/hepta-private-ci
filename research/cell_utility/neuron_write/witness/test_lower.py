import math
from fractions import Fraction as F
import unittest
import numpy as np

from .lower import (ELOW,LOG2_HIGH,UNIT,SCALE,bounds,certificate,propose,log_lower)
from ..locality.project import project


class Certificates(unittest.TestCase):
    def test_exp(self):
        for x,t in [(F(1),F(ELOW,UNIT)),(F(LOG2_HIGH,UNIT),2)]:
            self.assertGreater(sum(x**j/math.factorial(j) for j in range(14)),t)
        up,down = bounds()
        self.assertTrue(all(0<=d<=int(u) for u,d in zip(up,down,strict=True)))
        self.assertLessEqual(log_lower(1,2)/SCALE,math.log(.5))

    def test_minimum(self):
        random = np.random.default_rng(29)
        for r in range(60):
            x = random.normal(0,3,size=r+2).astype(np.float32)
            j = r//2
            p = np.exp(x.astype(float)-x.max())
            p /= p.sum()
            z,_ = project(x,j)
            q = np.exp(z-z.max())
            q /= q.sum()
            value = float(p@np.log(p/q))
            b = certificate(x,j,propose(x,j))/SCALE
            self.assertTrue(0<=b<=value+1e-12)
            self.assertLess(value-b,.007)
        with self.assertRaises(ValueError):
            certificate(x,j,{j:100})
        with self.assertRaises(ValueError):
            certificate(x,j,{0:ELOW})

    def test_rejected(self):
        with self.assertRaises(ValueError):
            certificate(np.array([0.,np.nan],dtype=np.float32),0,{})
