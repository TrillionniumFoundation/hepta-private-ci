import unittest

import numpy as np

from . import shared as v


class Common(unittest.TestCase):
    def test_degrees(self):
        a=np.zeros((2,85),np.int64)
        a[:,:2]=[[1,-1],[-1,2]]
        h=np.array([0,1])
        q=np.zeros((2,85),np.int64)
        q[1,0]=1
        high=q.copy()
        high[:,:2]=1
        # No admissible solution with an empty selection at these two bases.
        got,record=v.search(v.fit.native.build(),a,h,q,{5},high,[1,1])
        self.assertEqual((record["lower"],record["upper"]),(2,2))
        self.assertTrue((got@a.T>=h).all())

    def test_opposing(self):
        x=np.zeros(85,np.int64)
        a=x[None].copy()
        a[0,0]=-1
        h=np.ones(1,np.int64)
        first=v.proposal(a,h,x,[0])
        second=v.proposal(-a,h,x,[0])
        self.assertLess(first[0],0)
        self.assertGreater(second[0],0)
        self.assertEqual(v.unsigned(1),v.unsigned(2))
