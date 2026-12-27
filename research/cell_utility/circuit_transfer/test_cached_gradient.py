import unittest
import numpy as np
import cached_gradient as g


class Cached(unittest.TestCase):
    def test_gradient(self):
        rng = np.random.default_rng(901)
        for sign in (-1,1):
            w = rng.standard_normal((7,3))
            direction = rng.standard_normal(w.shape)
            x = rng.standard_normal(7)
            y = rng.standard_normal(3)
            loss = lambda t: sign*np.sum((x@(w+direction*t)-y)**2)/2
            slope = np.outer(x,g.adjoint(x@w,y,sign))
            self.assertAlmostEqual((loss(1e-5)-loss(-1e-5))/2e-5,float(np.sum(slope*direction)),places=7)

    def test_explicit_both_signs(self):
        rng = np.random.default_rng(709)
        for n in (1,4,10):
            z = rng.normal(size=(n,7))
            d = rng.normal(size=(n,3))
            for sign in (-1,1):
                v,b = (z[0],d[0]) if sign==-1 else (rng.normal(size=7),rng.normal(size=3))
                new,ref = g.explicit(z,d,v,b,sign)
                np.testing.assert_allclose(new,ref,rtol=0,atol=1e-10)
                # Compare transport in the dual basis to the independent primal answer.
                inv = np.linalg.inv(np.eye(n)+z@z.T)
                c = inv@d
                if sign==1:
                    k = z@v
                    t = inv@k
                    row = -g.adjoint(k@c,b,1)/(1+v@v-k@t)
                    out = z.T@(c-np.outer(t,row))+np.outer(v,row)
                else:
                    grad = g.adjoint(z[0]@z.T@c,b,-1)
                    out = z[1:].T@(c[1:]-np.outer(inv[1:,0],grad)/inv[0,0])
                np.testing.assert_allclose(out,ref,rtol=0,atol=1e-10)

    def test_speed_rule(self):
        self.assertTrue(g.summary([[100,115]]*27+[[115,100]]*3)["direct_advantage"])
        self.assertFalse(g.summary([[100,109]]*30)["direct_advantage"])
        self.assertFalse(g.summary([[100,200]]*26+[[200,100]]*4)["direct_advantage"])
        self.assertTrue(g.summary([[150,100]]*30)["reverse_advantage"])
