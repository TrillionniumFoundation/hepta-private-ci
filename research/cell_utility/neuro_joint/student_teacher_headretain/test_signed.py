import unittest

import numpy as np

from . import signed as s


class Signed(unittest.TestCase):
    def test_diff(self):
        a=np.zeros((2,85),np.int64)
        a[:,:2]=[[1,0],[-1,1]]
        h=np.array([0,1])
        bases=np.zeros((2,85),np.int64)
        bases[0,0]=-1
        bases[1,0]=1
        items=s.collect(a,h,bases)
        self.assertEqual(items[1][0],1)
        self.assertEqual(items[(1<<85)|2][0],2)
        self.assertEqual(items[2][0],3)

    def test_relax(self):
        rng=np.random.default_rng(114)
        for _ in range(60):
            masks=rng.integers(1,1<<10,size=14).tolist()
            lower=min(j.bit_count() for j in range(1024) if all(k&j for k in masks))
            chosen,_=s.optimum(masks,10)
            self.assertEqual(len(chosen),lower)
