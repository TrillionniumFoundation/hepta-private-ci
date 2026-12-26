import unittest

import numpy as np
from scipy.sparse import csr_matrix

from moment import choose,direction_operator,evaluate,fold,joint,lift,standardize,unscaled


class QuadraticDirections(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(52829)
        raw = rng.integers(0,2,(900,44)).astype(float)
        raw[:,-1] = 1
        self.x = csr_matrix(raw)
        self.mu = raw.mean(0)
        self.d = 1/np.sqrt(np.maximum(self.mu*(1-self.mu),.01))
        self.r = rng.normal(size=len(raw))
        self.u = rng.normal(size=(raw.shape[1],16))
        self.w = rng.normal(size=raw.shape[1])
        self.v = rng.normal(size=16)

    def test_diagonal_removed(self):
        z = (self.x.toarray()-self.mu)*self.d
        k = z.T@(self.r[:,None]*z)/len(z)
        np.fill_diagonal(k,0)
        a,_ = direction_operator(self.x,self.r,self.mu,self.d)
        np.testing.assert_allclose(a@self.u,k@self.u,atol=1e-12)
        u,info,_ = choose(self.x,self.r,self.mu,self.d,"spectral")
        expected = np.sort(np.abs(np.linalg.eigvalsh(k)))[::-1][:16]
        np.testing.assert_allclose(np.abs(info["eigenvalues"]),expected,atol=1e-9)
        self.assertEqual(u.shape,self.u.shape)

    def test_contributions(self):
        n = len(self.r)
        pooled,_ = direction_operator(self.x,self.r,self.mu,self.d)
        value = np.zeros_like(self.u)
        for i in range(7):
            rows = np.arange(n)%7==i
            a,_ = direction_operator(self.x[rows],self.r[rows],self.mu,self.d)
            value += int(rows.sum())*(a@self.u)/n
        np.testing.assert_allclose(value,pooled@self.u,atol=1e-12)

    def test_prediction(self):
        z = (self.x.toarray()-self.mu)*self.d
        for act in ("square","relu"):
            p,l = lift(self.mu,self.d,self.u,act)
            raw = unscaled(self.x,p,l,act)
            expected = (z@self.u)**2-(z*z)@(self.u**2) if act=="square" else np.maximum(0,z@self.u)
            np.testing.assert_allclose(raw,expected,atol=1e-10)
            if act=="square":
                a,_ = direction_operator(self.x,self.r,self.mu,self.d)
                np.testing.assert_allclose(raw.T@self.r/len(z),(self.u*(a@self.u)).sum(0),atol=1e-10)
            h,m,inv,corr = standardize(raw,l)
            params = fold(self.w,self.v,p,inv,corr)
            np.testing.assert_allclose(evaluate(self.x,params,act),self.x@self.w+h@self.v,atol=1e-10)

    def test_joint(self):
        h = (self.x@self.u)**2
        h = (h-h.mean(0))/h.std(0)
        a = np.column_stack((self.x.toarray(),h))
        direct = np.linalg.solve(a.T@a+4*np.eye(a.shape[1]),a.T@self.r)
        _,w,v = next(joint(self.x,h,self.r,(80,)))
        np.testing.assert_allclose(np.r_[w,v],direct,atol=1e-9)

    def test_constant_columns(self):
        x = np.ones((10,4))
        h,_,inv,_ = standardize(x,np.zeros((2,4)))
        self.assertTrue(np.all(h==0) and np.all(inv==0))
