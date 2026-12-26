import unittest

import numpy as np

from choice_model import MIX,contrast,fit,newton,quantities,pair_loss,objective,predictions
from method_data import WIDTH,Q
from method_model import sufficient,PENALTY


class Choice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        n,m = 167,7
        rng = np.random.default_rng(52834)
        cls.raw = rng.integers(0,Q+1,(n,m,WIDTH),dtype=np.uint16)
        cls.y = rng.integers(m,size=n)
        cls.g,cls.b = sufficient(cls.raw,cls.y)
        cls.extra = contrast(cls.raw,cls.y)

    def test_explicit_pairs(self):
        x = self.raw.astype(float)/Q
        n,m,d = x.shape
        a = x[np.arange(n),self.y][:,None,:]-x
        u = a.reshape(-1,d)
        direct = np.linalg.solve(u.T@u+3*np.eye(d),u.T@np.ones(len(u)))
        w = m*fit(self.g,self.b,self.extra,m,1,3)
        np.testing.assert_allclose(direct,w,atol=1e-13,rtol=0)
        self.assertAlmostEqual(pair_loss(x,self.y,w,3),pair_loss(x,self.y,direct,3),places=9)

    def test_extra_withdrawal(self):
        by = [contrast(self.raw[i::7],self.y[i::7]) for i in range(7)]
        np.testing.assert_array_equal(sum(by),self.extra)
        for i,q in enumerate(by):
            keep = np.arange(len(self.y))%7!=i
            np.testing.assert_array_equal(self.extra-q,contrast(self.raw[keep],self.y[keep]))
        with self.assertRaises(ValueError):
            contrast(self.raw,self.y-1)

    def test_covariance(self):
        x = self.raw.astype(float)/Q
        n,m,d = x.shape
        for gamma in MIX[:-1]:
            p = (1-gamma)/m+gamma*np.eye(m)[self.y]
            mu = (x*p[:,:,None]).sum(axis=1)
            z = x-mu[:,None,:]
            cov = z.reshape(-1,d).T@(z*p[:,:,None]).reshape(-1,d)
            expected = (1-gamma)*(self.g+gamma*self.extra)/(m*m*Q*Q)
            np.testing.assert_allclose(cov,expected,atol=2e-13,rtol=0)

    def test_newton(self):
        n,m,d = self.raw.shape
        reg = n*PENALTY
        first = m*fit(self.g,self.b,self.extra,m,0,m*reg)
        steps = list(newton(self.raw,self.y,first))
        self.assertTrue(steps[-1][-1])
        self.assertLessEqual(steps[-1][1]["grad_inf"],1e-7)
        self.assertTrue(all(i[1]["objective"]>j[1]["objective"]-1e-9
                            for i,j in zip(steps,steps[1:])))
        for w,r,_ in steps:
            z = predictions(self.raw,w)
            self.assertAlmostEqual(objective(z,self.y,w,reg),r["objective"],places=9)

    def test_derivative(self):
        rng = np.random.default_rng(52835)
        w = rng.normal(size=WIDTH)/10
        v = rng.normal(size=WIDTH)
        e = 1e-6
        at = lambda u:quantities(self.raw,self.y,u,3.5)
        _,f,g,h = at(w)
        _,right,a,_ = at(w+e*v)
        _,left,b,_ = at(w-e*v)
        self.assertAlmostEqual((right-left)/(2*e),g@v,places=5)
        np.testing.assert_allclose((a-b)/(2*e),h@v,atol=1e-7,rtol=0)
