import unittest
import numpy as np
from .minimax import extreme,optimize,partition


class Tests(unittest.TestCase):
    def test_ties(self):
        st,n,ids = partition(np.array([8,8,7,7,7]))
        z,v = extreme(np.array([.2,.2,.4,.7,.7]),st,ids)
        self.assertEqual(v.tolist(),[0,3])
        with self.assertRaises(ValueError):
            partition(np.array([1,2,1]))

    def test_bound(self):
        # One-dimensional exhaustive check at 2,001 points, with an analytic minimizer.
        # For w in [0,1], max((w-1)^2,w^2) is the first term until .5.
        x = np.ones((2,1))
        y = np.array([[1.],[0.]])
        g = np.zeros(2)
        for rho in (.25,.5,1.):
            m,w,r = optimize(x,y,g,rho)
            self.assertAlmostEqual(m[0,0],1/6)
            opt = (1+rho)/6
            exact = (1+rho)*(opt-1)**2+(1-rho)*opt**2+4*opt**2
            self.assertLessEqual(r["lower"],exact+1.e-12)
            self.assertGreaterEqual(r["upper"],exact-1.e-12)
            grid = np.linspace(-1,1,2001)
            a,b = grid**2,(grid-1)**2
            obj = (1-rho)*(a+b)+2*rho*np.maximum(a,b)+4*a
            self.assertTrue(np.all(obj>r["lower"]-1.e-12))
            self.assertLess(r["gap"],.01)

    def test_error_proxy(self):
        gen = np.random.default_rng(528)
        a = gen.normal(size=(3000,7))
        y = gen.integers(0,7,len(a))
        loss = np.sum((a-np.eye(7)[y])**2,axis=1)
        self.assertTrue(np.all(loss[a.argmax(axis=1)!=y]>=.5))
