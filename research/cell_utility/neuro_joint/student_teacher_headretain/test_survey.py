import unittest

import numpy as np

from . import survey as s

g=s.g


class Restore(unittest.TestCase):
    def test_release(self):
        rng=np.random.default_rng(5)
        for _ in range(30):
            q=rng.integers(-4,5,size=(7,8))
            a=rng.integers(-2,3,size=(23,8))
            d=rng.integers(-1,2,size=8)
            a[a@d<0]*=-1
            h=(a@d>0).astype(np.int64)
            prior,steps,reset=g.tie_anchor(q,d,a,h)
            self.assertFalse(reset.any())
            got=g.restore(q,prior,a,h,range(8))
            for base,x,y in zip(q,prior,got,strict=True):
                for j in range(8):
                    nxt=x.copy()
                    nxt[j]=base[j]
                    if (a@nxt>=h).all():
                        x=nxt
                self.assertTrue(np.array_equal(y,x))

    def test_packing(self):
        a=np.array([[1,0,0],[-2,0,0],[0,1,1],[0,1,0]])
        choices=g.pack(a,np.array([[1,-1,2,-3],[-1,2,3,1]]))
        self.assertEqual(choices,[[0,2],[1,3]])

    def test_blocked(self):
        a=np.array([[1,0],[0,1],[0,-1]])
        q=np.array([[0,4],[1,-4],[1,0]])
        h=np.array([1,0,0])
        result=s.census(q,np.array([1,0]),a,h)
        self.assertEqual(result["blocked"],2)
        self.assertEqual(result["fixed_proof"],[2,1,-1])
