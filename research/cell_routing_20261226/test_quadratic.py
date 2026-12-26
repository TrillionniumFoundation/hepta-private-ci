import unittest

import numpy as np

from quadratic import (D,N,P,S,canonical,compiled,expand,explicit,forward,gradient_check,
                       lift,moments,penalty)


class Polynomial(unittest.TestCase):
    def test_factorization(self):
        rng = np.random.default_rng(88)
        x = rng.integers(2,size=(121,D)).astype(float)
        x[:,-1] = 1
        theta = rng.normal(size=(P,1))
        p = lift(theta)
        np.testing.assert_allclose(canonical(p),theta,atol=1e-12)
        np.testing.assert_allclose(explicit(x)@theta,forward(x,p),atol=1e-11)
        np.testing.assert_allclose(p[1].T@p[1],np.eye(N),atol=1e-12)

    def test_gradient(self):
        checks = gradient_check()
        self.assertGreaterEqual(sum(x["count"] for x in checks.values()),80)

    def test_equivalent_parameterizations(self):
        rng = np.random.default_rng(19)
        theta = rng.normal(size=(P,1))
        w,u,v = lift(theta)
        a,b = [w,u,v],[w,3*u,v/9]
        self.assertAlmostEqual(penalty(a,"coefficients")[0],penalty(b,"coefficients")[0])
        self.assertNotAlmostEqual(penalty(a,"weights")[0],penalty(b,"weights")[0])

    def test_extremes_and_merges(self):
        x = np.zeros((11,D),np.uint8)
        x[-1] = 1
        x[:,64] = 1
        x[:4,:10] = 1
        y = np.arange(len(x),dtype=np.uint8)%2
        with compiled({}) as native:
            h = moments(native,x,y)
            self.assertEqual(len(h),S+P)
            self.assertTrue(np.array_equal(h,moments(native,x[:5],y[:5])+moments(native,x[5:],y[5:])))
            a,b = expand(native,h)
            z = explicit(x.astype(float))
            self.assertTrue(np.array_equal(a,z.T@z))
            self.assertTrue(np.array_equal(b[:,0],z.T@y))
            for at in ((0,63),(1,64)):
                broken = x.copy()
                broken[at] = 2
                with self.assertRaises(ValueError):
                    moments(native,broken,y)
            with self.assertRaises(ValueError):
                moments(native,x,y+2)
