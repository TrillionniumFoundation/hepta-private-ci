"""Numerical conformance, including all published native24_cyclic_tests final values."""
import unittest
import numpy as np
from .transfer import (POINTS,upper,encode,decode,grid,extension,same,
                       calibrated,inverse,retarget)

# 9b4247e5f3bfa96ffbb15f55c4e1ae170db0de29, blob 90daaa73365471d8f25f271fd597590417384bb8.
CASES = np.frombuffer(bytes.fromhex("""
    3fe62e42eaa11b24 3e5198b35728a82f 3e53c94d15a7a443 3fe62e4776435122 3fd9f322d2592a9b 3fcc8fecdda5ddb3 3fedc1496e101a35 3fedd8fc25868353 3fedd31b3dc289d3 3feddc6d81dc08eb 3feddde4d18a5006 
    3fe62e42bd8858ea 3e77e7068256fab7 be64ef2912aabd9b 3fe62e482eaae216 3fd9f31606502fa2 3fcc902b7e48df24 3fedc149660284a0 3fedd8fc20281f9b 3fedd31b4320ed8b 3feddc6d7c7da533 3feddde4d6e8b3be 
    3fe62e42be3050aa 3e7ea92cc07c0926 be7b0b66ad0148cb 3fe62e475c7c32b7 3fd9f311282a4d5c 3fcc904763ad9ecb 3fedc14962c9e264 3fedd8fc213b0059 3fedd31b4433ce4a 3feddc6d794502f7 3feddde4dc471777
"""),'>f8').astype(float).reshape(3,11)


def oracle(mu):
    dx = 1./6.
    d = .65**2/(2.*dx*dx)
    u,v = d+max(-mu,0.)/dx,d+max(mu,0.)/dx
    matrix = np.eye(24)*(u+v)-np.eye(24,k=1)*v-np.eye(24,k=-1)*u
    matrix[0,0] += d
    matrix[-1,-1] += d
    rhs = np.zeros(24)
    rhs[-1] = v+d
    return np.linalg.solve(matrix,rhs)[11]


def residual():
    w = CASES[:,:6].reshape(3,2,3)
    return ((grid(decode(encode(w),3))-CASES[:,6:])**2).sum(axis=1)


class TestNative(unittest.TestCase):
    def test_origin(self):
        self.assertLess(abs(upper(0.)-23./48.),1.e-14)
        x = np.linspace(-.95,.65,201)
        self.assertLess(np.max(np.abs(upper(x)-np.array([oracle(mu) for mu in x]))),2.e-14)
        self.assertTrue((np.diff(upper(x))>0).all())

    def test_fixture(self):
        self.assertTrue((residual()<=1.e-26).all())
        w = CASES[:,:6].reshape(3,2,3)
        self.assertEqual(encode(w),w.astype('>f8').tobytes())
        self.assertTrue(np.array_equal(w,decode(encode(w),3)))
        for i,x in enumerate(POINTS):
            np.testing.assert_array_equal(extension(w,np.tile(x,(3,1))),grid(w)[:,i])

    def test_format(self):
        for x in [bytes(248),bytes(47),bytes(49),bytes(96),bytearray(48)]:
            with self.assertRaises(ValueError):
                decode(x,1)
        for v in (3.00000000001,np.inf,-np.inf,np.nan):
            with self.assertRaises(ValueError):
                decode(np.full(6,v,dtype='>f8').tobytes(),1)
        with self.assertRaises(ValueError):
            encode(np.zeros((2,6)))

    def test_inverse(self):
        p = np.linspace(.01,.92,600)
        c,s = inverse(p,0.)
        self.assertFalse(s.any())
        self.assertLess(np.max(abs(same(c)-p)),2.e-13)
        c,s = inverse([0.,1.],0.)
        self.assertTrue(s.all())
        self.assertEqual(c.tolist(),[-3.,3.])

    def test_anchors_and_offset(self):
        y = np.array([[.3,.62,.88],[.62,.41,.88]])
        a,s = calibrated(y)
        self.assertFalse(s.any())
        w = np.repeat(a[:,None,:],2,axis=1)
        self.assertLess(np.abs(grid(w)[:,:3]-y).max(),1.e-13)
        x = np.array([[.1,.1],[.4,.55]])
        b,t = retarget(a,x,np.array([.49,.7]))
        self.assertFalse(t.any())
        np.testing.assert_array_equal(b[:,1:],a[:,1:])
        self.assertLess(np.abs(extension(np.repeat(b[:,None,:],2,axis=1),x)-[.49,.7]).max(),1.e-13)

    def test_invalid(self):
        for v in (np.nan,np.inf,-.01,1.001):
            with self.assertRaises(ValueError):
                inverse(v,0.)
        with self.assertRaises(ValueError):
            calibrated(np.zeros((1,5)))
        with self.assertRaises(ValueError):
            extension(np.zeros((1,2,3)),np.full((1,2),np.nan))
