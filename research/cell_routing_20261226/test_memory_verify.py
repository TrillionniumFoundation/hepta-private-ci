import unittest

import numpy as np

from memory_verify import solutions


class Blocks(unittest.TestCase):
    def test_orthogonal(self):
        # Include the intercept in each row. Their dot product is zero.
        x = solutions(np.array([[1.,1.]]),np.array([[-1.,1.]]),np.array([.5]),np.array([-.5]))
        for j in (3,4,5,6,7):
            np.testing.assert_allclose(x[j],x[2],atol=1e-13)
        for j in (8,9,10):
            np.testing.assert_allclose(x[j],x[1],atol=1e-13)

    def test_interacting(self):
        a = np.array([[1.,1.]])
        b = np.array([[0.,1.]])
        x = solutions(a,b,np.array([.5]),np.array([-.5]))
        np.testing.assert_allclose(x[2],[1.,-.5])
        np.testing.assert_allclose(x[3],[.25,-.5])
        np.testing.assert_allclose(x[4],x[2])
        np.testing.assert_allclose(x[6],x[2])
        np.testing.assert_allclose(x[9],[0.,-.75])
        self.assertGreater(np.linalg.norm(x[9]-x[1]),.1)
        np.testing.assert_allclose(x[3]@b.T,x[1]@b.T)
        self.assertGreater(np.linalg.norm(x[3]-x[1]),.1)

    def test_error_decomposition(self):
        rng = np.random.default_rng(53331)
        for i in (2,3,7,11):
            a,b = rng.normal(size=(2,i,3*i))
            ya,yb = rng.normal(size=(2,i))
            x = solutions(a,b,ya,yb)
            np.testing.assert_allclose(x[2],x[4],atol=1e-12)
            np.testing.assert_allclose(x[2],x[6],atol=1e-12)
            # The two ways of retaining a contribution are orthogonal.
            self.assertAlmostEqual(float(np.dot(x[3]-x[1],x[9]-x[1])),0.,places=11)
            total = np.linalg.norm(x[3]-x[1])**2+np.linalg.norm(x[9]-x[1])**2
            self.assertAlmostEqual(total,np.linalg.norm(x[0])**2,places=11)

    def test_reverse(self):
        a = np.array([[1.,0.,1.],[1.,1.,1.]])
        b = np.array([[0.,0.,1.]])
        x = solutions(a,b,np.array([-.5,.5]),np.array([.5]))
        y = solutions(b,a,np.array([.5]),np.array([-.5,.5]))
        np.testing.assert_allclose(x[3],y[5],atol=1e-14)
        np.testing.assert_allclose(x[4],y[6],atol=1e-14)
