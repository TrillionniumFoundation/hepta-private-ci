import unittest

import numpy as np

from . import choose as m

z=m.z


class Fusion(unittest.TestCase):
    def test_identical_head_counterexample(self):
        self.assertEqual(z.indistinguishable(),[["1/5","0","1/6"],["1/5","0","2/11"]])

    def test_ridge_once(self):
        rows=np.zeros((2,z.s.w.SIZE),np.int64)
        rows[:,0]=[6,1]
        rows[0,-z.N]=2
        local=np.zeros((2,z.N),np.int64)
        local[0,0]=round(z.Q/5)
        h,b,fuse=z.combine(rows,local,np.array([42,30]))
        np.testing.assert_array_equal(h.diagonal(),[11]+[4]*84)
        self.assertEqual(b[0],2)
        self.assertEqual(fuse[:,0].tolist(),[local[0,0],42*local[0,0]])
        target=np.zeros(z.N,dtype=np.int64)
        target[0]=round(2*z.Q/11)
        self.assertGreater(z.errors(h,b,target,fuse[0],2)[3],0)
        self.assertGreater(z.errors(h,b,target,fuse[1],72)[5],0)

    def test_score_invariance(self):
        x=np.zeros((2,7,z.N),np.int64)
        x[1,3,0]=x[1,4,0]=3
        q=np.zeros((3,z.N),np.int64)
        q[:,0]=[-1,0,1]
        self.assertEqual(m.decide(x,q).tolist(),[[0,0],[0,0],[0,3]])
        np.testing.assert_array_equal(m.decide(x[:1],q),m.decide(x,q)[:,:1])
        np.testing.assert_array_equal(m.decide(x[::-1],q[::-1]),z.actions(x,q)[::-1,::-1])
        np.testing.assert_array_equal(z.actions(x,q*72),m.decide(x,q))

    def test_bounds(self):
        x=np.zeros((1,7,z.N),np.int64)
        q=np.ones((1,z.N),np.int64)
        self.assertRaises(ArithmeticError,z.actions,x,q*(576*z.Q+1))
        x[0,1,3]=5
        self.assertRaises(ArithmeticError,z.actions,x,q)
