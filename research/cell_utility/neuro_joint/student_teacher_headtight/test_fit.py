import unittest

import numpy as np

from . import fit


class Bracket(unittest.TestCase):
    def test_two(self):
        proc=fit.native.build()
        a=np.zeros((2,85),np.int64)
        a[:,:2]=[[1,-1],[-1,2]]
        h=np.array([0,1])
        q=np.zeros((2,85),np.int64)
        q[1,0]=1
        high=np.ones_like(q)
        groups=fit.prior.initial(a,h,q,[])
        cuts,rows=fit.process(proc,a,h,q,high,groups,2)
        self.assertEqual([x[:3] for x in rows],[[2,2,"exact"],[1,1,"exact"]])
        self.assertTrue(cuts)
