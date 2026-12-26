from fractions import Fraction
import unittest
import numpy as np
from .box import bounds,certify,screen,solve


class TestBox(unittest.TestCase):
    def test_small(self):
        eye = np.eye(3,dtype=object)
        p = np.array([[-2,0,0],[0,3,0],[0,0,5]],dtype=object)
        b = np.array([11,3,2],dtype=object)
        s,z = certify(p,b,[-1,1,1],[0,1,2])
        self.assertEqual(z,[Fraction(1,2),Fraction(1,3),Fraction(1,5)])
        self.assertEqual(s,Fraction(69,10))
        with self.assertRaises(ValueError):
            certify(p,b,[1,1,1],[0,1,2])
        with self.assertRaises(ValueError):
            solve(0*eye,[1,2,3])

    def test_signed(self):
        # 3D box with mixed normals. Each extreme needs three active normals.
        a = np.array([[1.,1.,1.],[1.,-1.,2.],[3.,1.,-1.]])
        u = np.vstack([np.zeros(4),np.column_stack((-np.ones(6),np.vstack((a,-a))))])
        k,h = np.ones((1,1)),np.array([[1.,0.,0.,0.]])
        mats = [np.eye(4)[i:i+1] for i in (1,2,3)]
        pairs,cert = bounds(k,h,mats,u)
        maxima = np.abs(np.linalg.inv(a)).sum(axis=1)
        np.testing.assert_allclose(np.array(pairs,dtype=float),np.stack((-maxima,maxima),axis=1))
        self.assertEqual(len(cert),6)
        v = np.vstack([np.zeros(4),[-1.,1.,0.,0.],[-10.,1.,0.,0.]])
        r = screen(k,h,mats,v,[1,2],[pairs])
        self.assertEqual(r.tolist(),[[maxima[0]>=1,False]])

    def test_union_includes_tie(self):
        k,h = np.ones((1,1)),np.array([[1.,0.]])
        v = np.array([[1.,0.],[0.,1.]])
        mats = [np.array([[0.,1.]]),np.zeros((1,2)),np.zeros((1,2))]
        r = screen(k,h,mats,v,[1],[[(-1,Fraction(1,2))]*3,[(-1,1)]*3])
        self.assertTrue(r[0,0])

    def test_large_dual(self):
        k = 2**170
        a = np.array([[k,0,0],[1,k,0],[0,1,k]],dtype=object)
        x = solve(a,np.array([1,0,0],dtype=np.int64))
        self.assertEqual(x,[Fraction(1,k),-Fraction(1,k**2),Fraction(1,k**3)])
