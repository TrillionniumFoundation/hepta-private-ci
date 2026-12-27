import unittest
import numpy as np
from .accelerate import packet,accelerated
from .majorize import solve


class Packed(unittest.TestCase):
    def test_contrast(self):
        a = np.array([[1.,-1.,2.,-2.],[-8.,-7.,-6.,21.]])
        for short in (True,False):
            b,s = packet(a,short)
            np.testing.assert_array_equal(a,b)
            self.assertEqual(s,64-16*short)

    def test_two_steps(self):
        gen = np.random.default_rng(432)
        x = gen.normal(size=(257,39))
        x[:,-1] = 1
        y = np.arange(len(x))%5
        part = np.arange(len(x))%8
        baseline,_,_ = solve(x,y,part,2)
        plain,_,_ = accelerated(x,y,part,False,2)
        np.testing.assert_array_equal(plain[2],baseline[2])
        plain,m,_ = accelerated(x,y,part)
        small,n,_ = accelerated(x,y,part,True)
        for j in plain:
            np.testing.assert_allclose(plain[j],small[j],atol=1e-9)
        self.assertEqual(4*m["updates"][64][-1],5*n["updates"][64][-1])
