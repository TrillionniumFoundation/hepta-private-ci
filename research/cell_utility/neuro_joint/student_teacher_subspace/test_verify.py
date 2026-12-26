from unittest import TestCase

import numpy as np

from . import verify as v


class Verify(TestCase):
    def test_cost(self):
        grid=np.tile(np.asarray([-10,5,5,5,5,5,5,5]),(6,1))
        self.assertEqual(v.payback(grid),["-10.0","5",4,4,4])
        self.assertEqual(v.payback(-grid)[2:],[1,1,None])
        self.assertEqual(v.payback(grid*0)[2:],[None,None,None])

    def test_subspaces(self):
        raw=np.zeros((217,v.s.w.SIZE),dtype=np.int16)
        raw[0,0]=1
        raw[1,85]=1
        raw[73,-v.s.w.N]=2
        self.assertEqual(v.update_space(raw,raw.cumsum(axis=0,dtype=np.int64)),
                         {"initial":1,"72":1,"144":2,"216":2,"joined":2})
