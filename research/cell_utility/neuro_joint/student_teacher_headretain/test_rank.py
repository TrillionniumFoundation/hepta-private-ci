import unittest

import numpy as np

from . import rank as v


class Ranks(unittest.TestCase):
    def test_integer(self):
        rows=[[0,2,-3,0],[1,4,0,6],[2,6,3,12]]
        pivots,reduced=v.eliminate(rows,range(4))
        self.assertEqual(pivots,[0,1])
        self.assertEqual(reduced,[[1,0,6,6],[0,2,-3,0]])

    def test_fraction(self):
        rows=[[2,-1],[-2,1],[1,0]]
        a=np.array(rows)
        h=np.array([0,0,1])
        proofs,locked=v.forced(a,h)
        self.assertEqual(locked,[0,1])
        pivots,basis=v.eliminate(a[locked],range(2))
        u=v.strict(a,locked,pivots)
        q=np.array([[3,2],[1,3],[-3,-2]])
        out,events=v.update(q,a,h,np.array([2,4]),u,pivots,basis)
        self.assertEqual(events["divisibility"],1)
        self.assertEqual(out.tolist(),[[1,2],[2,4],[1,2]])

    def test_precision(self):
        n=(1<<40)
        a=[[n,n-1],[n+1,n]]
        self.assertEqual(v.rowrank(a,2),2)
