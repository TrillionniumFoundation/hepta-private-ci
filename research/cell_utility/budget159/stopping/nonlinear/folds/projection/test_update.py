import unittest

import numpy as np
from .update import candidates, direct, null_basis, objective, predict, ridge, rms, STEPS


class Checks(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(24)
        self.x = rng.normal(size=(100,15))
        self.h = rng.normal(size=(100,7))
        self.y = rng.integers(0,5,size=100)
        self.labels = np.eye(5)[self.y]
        self.v = rng.normal(size=(7,5))
        self.d = rng.normal(size=(15,7))
        self.anchors = np.repeat(self.x[:6],2,axis=0)
        self.q = null_basis(self.anchors)

    def test_gradient(self):
        def f(d):
            return objective(self.x,self.h,self.labels,self.v,d)
        _,g = f(self.d)
        for j in (0,12,34,78,104):
            e = np.zeros_like(g)
            e.flat[j] = 1.e-5
            self.assertAlmostEqual((f(self.d+e)[0]-f(self.d-e)[0])/2e-5,g.flat[j],places=8)

    def test_normal(self):
        d = direct(self.x,self.h,self.labels,self.v)
        c = self.v-self.v.mean(axis=1,keepdims=True)
        x = self.x/rms(self.h)
        b = 4*(self.labels-.2)-self.h@c/rms(self.h)
        resid = (x@d)@c-b
        np.testing.assert_allclose(x.T@resid+.01*np.mean(np.sum(x*x,axis=0))*d@c,0,atol=1e-10)
        np.testing.assert_allclose(d@c@np.linalg.pinv(c),d,atol=1e-10)
        with self.assertRaises(ValueError):
            ridge(np.zeros_like(x),b)

    def test_retention(self):
        self.assertEqual(self.q.shape,(15,9))
        for method in ("protected_direct","protected_bp"):
            run = list(candidates(method,self.x,self.h,self.y,self.v,self.q))
            self.assertEqual(tuple(j for j,d in run),STEPS if method.endswith("bp") else (1,))
            for j,d in run:
                np.testing.assert_allclose(self.anchors@d,0,atol=1.e-12)
                states = self.h+self.x@d
                truth = (states/rms(states)@self.v).argmax(axis=1)
                np.testing.assert_array_equal(predict(method,self.x,self.h,self.v,d),truth)
