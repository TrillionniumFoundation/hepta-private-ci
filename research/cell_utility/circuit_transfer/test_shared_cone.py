import unittest
from fractions import Fraction
import numpy as np
import shared_cone as sc
from shared_select import prefer


class Solve(unittest.TestCase):
    def test_scalar(self):
        # Minimise z^2/2 + (1-z)_+^2/(2 eps).
        x = np.ones((1,1))
        u = np.array([[1.],[0.]])
        h,info = sc.solve(x,x,u,np.array([0]),np.array([[-np.inf,1.]]))
        self.assertAlmostEqual(h[0,0],1/(1+sc.PENALTY),12)
        self.assertLess(abs(info["absolute_gap"]),1.e-11)

    def test_conflict(self):
        x = np.ones((2,1))
        u = np.array([[1.],[0.]])
        h,info = sc.solve(x,np.eye(1),u,np.array([0,1]),np.array([[-np.inf,1.],[1.,-np.inf]]))
        self.assertAlmostEqual(h[0,0],0.,6)
        self.assertGreater(info["max_deficit"],.99)

    def test_compression(self):
        rng = np.random.default_rng(7)
        X,U = rng.normal(size=(5,9)),rng.normal(size=(6,7))
        G = sc.metric(X)
        b = rng.normal(size=(5,6))
        w = np.array([0,1,2,3,4])
        b[np.arange(5),w] = -np.inf
        h,info = sc.solve(X,G,U,w,b)
        from scipy.linalg import cholesky
        i,j = np.nonzero(np.isfinite(b))
        L = cholesky(G,lower=True)
        A = np.stack([np.outer(np.linalg.solve(L,X[k]),U[w[k]]-U[t]).ravel()
                      for k,t in zip(i,j)])
        dual = sc.reduced(A@A.T,b[i,j])
        expected = np.linalg.solve(L.T,(A.T@dual).reshape(9,7))
        np.testing.assert_allclose(h,expected,rtol=1.e-7,atol=1.e-8)
        self.assertLess(abs(info["absolute_gap"]),1.e-7)

    def test_ortho(self):
        u = np.random.default_rng(9).normal(size=(4,8))
        p = sc.ortho(u)
        np.testing.assert_allclose(p@p,p,atol=1.e-13)
        np.testing.assert_allclose((u[1:]-u[0]) @ p,0.,atol=1.e-13)

    def test_eligibility(self):
        row = lambda j,k: dict(protect=dict(changed=j,tokens=20,kl=0),calibration=str(k),i=0)
        self.assertLess(prefer(row(1,0)),prefer(row(2,1)))
        self.assertLess(prefer(row(1,Fraction(2,3))),prefer(row(0,Fraction(1,2))))

    def test_bad_system(self):
        a = np.ones((1,1))
        with self.assertRaises(ValueError):
            sc.solve(a,a,a,[0],a*np.nan)
