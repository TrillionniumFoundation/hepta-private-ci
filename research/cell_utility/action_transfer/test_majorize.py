import unittest
import numpy as np
from .majorize import gradient,eval_rows,solve


class Majorization(unittest.TestCase):
    def test_envelope(self):
        rng = np.random.default_rng(59)
        x = rng.normal(size=(480,12))
        x[:,-1] = 1
        w = rng.normal(size=(12,5))
        y = rng.integers(0,5,len(x))
        g = [(x,y)]
        f,r = gradient(g,w)
        for _ in range(32):
            v = rng.normal(size=w.shape)
            a = gradient(g,w+1e-6*v)[0]
            b = gradient(g,w-1e-6*v)[0]
            self.assertAlmostEqual((a-b)/2e-6,(v*r).sum(),places=5)
            hi = f+(v*r).sum()+.25*((x@v)**2).sum()+.5*(v[:-1]**2).sum()
            self.assertLessEqual(gradient(g,w+v)[0],hi)
        s,m,t = solve(x,y,np.arange(len(y))%8)
        z,_,_ = solve(x,y,np.zeros(len(y),dtype=int))
        for j in s:
            np.testing.assert_allclose(s[j],z[j],atol=1e-10)
        self.assertTrue(np.all(np.diff(m["loss"])<=1e-7))
        self.assertEqual(len(m["lower_bound"]),64)

    def test_binary(self):
        # Along a balanced binary contrast, the local curvature is exactly 1/2.
        x = np.ones((2,1))
        y = np.array([1,0])
        a = 1e-3
        f0,_ = eval_rows(np.zeros((2,2)),y)
        f1,_ = eval_rows(x@np.array([[a,-a]]),y)
        self.assertAlmostEqual((f1-f0)/(a*a),1.,places=6)
        s,m,_ = solve(x,y,np.array([0,1]))
        self.assertEqual(m["loss"][-1],m["loss"][0])
        self.assertRaises(ValueError,solve,x*0,y,np.array([0,1]))
