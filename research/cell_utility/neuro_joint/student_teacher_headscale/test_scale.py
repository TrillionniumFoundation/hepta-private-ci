from fractions import Fraction
from itertools import product
import unittest

import numpy as np

from . import rounding as z

g=z.g


class Load(unittest.TestCase):
    def test_signed(self):
        values=np.arange(-123,124)
        for d in z.DIVISORS:
            self.assertEqual(z.divide(values,d).tolist(),[round(Fraction(int(k),d)) for k in values])

    def test_span(self):
        # Two opposing preferences. One forces the bias, the reverse bounds the minimum scale.
        arcs=(np.array([[0,1],[1,0]]),np.arange(2),np.array([0,1]),np.array([[2,1],[3,2]]))
        steps,bias=g.solve(arcs,np.array([4,4]))
        self.assertEqual(steps.tolist(),[3,-1])
        self.assertEqual(bias[0].tolist(),[0]+[-2]*6)

    def test_small(self):
        rng=np.random.default_rng(4219)
        for _ in range(100):
            pairs=np.array([(0,1),(0,2),(1,0),(1,2),(2,0),(2,1)])
            arcs=pairs,np.arange(6),rng.integers(0,5,size=6),rng.integers(-4,5,size=(1,6))
            scale=np.array([rng.integers(0,6)])
            got=g.graph(arcs,scale,cap=4)
            ok,bias=g.closure(got)
            options=[]
            for u,v in product(range(-4,1),repeat=2):
                w=np.array([0,u,v,v,v,v,v])
                if (w[None,:]-w[:,None]<=got[0]).all():
                    options.append(-v)
            self.assertEqual(bool(ok[0]),bool(options))
            if options:
                self.assertEqual(-bias[0,6],min(options))
