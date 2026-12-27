import unittest
import numpy as np
from .nested import threshold,compare


class Nested(unittest.TestCase):
    def test_exact(self):
        rng = np.random.default_rng(84)
        for _ in range(120):
            n = rng.integers(1,5,size=10)
            y = rng.integers(0,3,size=sum(n))
            c = rng.integers(1,3,size=sum(n))
            g = rng.integers(-5,6,size=sum(n)).astype(float)
            x,score = threshold(y,c,g,n)
            def count(v):
                ok = np.where(g>v,c,0)==y
                return np.logical_and.reduceat(ok,n.cumsum()-n).sum()
            self.assertEqual(score,max(count(t) for t in range(-6,7)))
            self.assertEqual(score,count(x))

    def test_equal(self):
        x,s = threshold(np.array([0,1]),np.ones(2),np.zeros(2),np.array([2]))
        self.assertEqual(s,0)
        a,b = compare(np.eye(2),np.ones((2,3)))
        self.assertEqual(a.tolist(),[1,1])
        self.assertEqual(b.tolist(),[0.,0.])
