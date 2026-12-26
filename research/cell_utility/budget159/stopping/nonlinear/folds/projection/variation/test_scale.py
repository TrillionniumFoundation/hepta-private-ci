import unittest
import numpy as np
from .scale import counts,energy,solution


class Tests(unittest.TestCase):
    def test_constant(self):
        with self.assertRaises(ValueError):
            energy(np.ones((15,3)))
        x = np.random.default_rng(17).normal(size=(30,7))
        a,b = energy(x+100.)
        self.assertGreater(a,100*b)
        self.assertAlmostEqual(b,energy(x)[1],places=10)

    def test_normal_equation(self):
        rng = np.random.default_rng(44)
        x = rng.normal(size=(90,12))+10.
        h = rng.normal(size=(90,11))
        v = rng.normal(size=(11,6))
        y = rng.integers(0,6,90)
        d = solution(x,h,y,v)
        c = v-v.mean(axis=1,keepdims=True)
        r = np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1e-5)
        a = x/r
        error = (h+x@d)@c/r-4*(np.eye(6)[y]-1/6)
        np.testing.assert_allclose(a.T@error+.01*energy(a)[1]/12*d@c,0,atol=1.e-8)

    def test_status(self):
        q = counts(np.array([-1,0,1,0,2,1,-1]),np.array([0,0,0,1,2,3,4]),
                   np.array([10,20,30,40,50,60,60]))
        self.assertEqual(q,dict(rows=7,trials=6,correct=2,exact=2,replies=1,selected=1,
                                tools=4,wrong=1,false_call=1,missed=1,invalid_reply=1,invalid_tool=1))
