import unittest

import numpy as np

from . import pairs as p


class Pairs(unittest.TestCase):
    def test_hit(self):
        rng=np.random.default_rng(63)
        for _ in range(60):
            masks=rng.integers(1,512,size=12).tolist()
            active,_=p.minimum(masks)
            points=sum(1<<k for k in active)
            self.assertTrue(all(points&x for x in masks))
            self.assertEqual(len(active),min(k.bit_count() for k in range(512) if all(k&x for x in masks)))

    def test_cancel(self):
        a=np.array([[1,-1,0],[-1,0,1]])
        h=np.array([0,1])
        q=np.array([[2,3,0],[-2,4,0]])
        combos,everyone=p.pairs(a,h,q)
        self.assertEqual(combos[6],[everyone,[[0,1]]])
