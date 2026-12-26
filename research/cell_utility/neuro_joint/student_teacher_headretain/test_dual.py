import unittest

import numpy as np

from . import dual as v


class Cuts(unittest.TestCase):
    def test_dual(self):
        a=np.array([[1,-1],[-1,2]],np.int64)
        h=np.array([0,1],np.int64)
        q=np.array([0,0],np.int64)
        raw=v.oracle(a,h,q,[0],v.template(a))
        coeff,bound=v.row(a,h,raw)
        self.assertGreater(bound,0)
        self.assertNotIn(0,v.labels(coeff))
        proofs,verdicts=v.search(a,h,q[None],[],budget=1)
        self.assertTrue(proofs)
        self.assertEqual(verdicts[0][0],"excluded")
        _,verdicts=v.search(a,h,q[None],[],budget=2)
        self.assertEqual(verdicts[0][0],"head")

    def test_sign(self):
        a=np.array([[-1,1],[1,0]],np.int64)
        h=np.array([1,0],np.int64)
        q=np.array([4,-1],np.int64)
        w=v.proposal(a,h,q,[1,85])
        self.assertTrue((a@w>=h).all())
        self.assertLessEqual(w[0],q[0])
        self.assertGreaterEqual(w[1],q[1])

    def test_safety(self):
        a=np.array([[1,-1],[-1,1]])
        h=np.array([0,0])
        with self.assertRaises(Exception):
            v.row(a,h,[[0,-1],[1,1]])
        with self.assertRaises(Exception):
            v.decode([1,86])
