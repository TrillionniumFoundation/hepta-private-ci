from fractions import Fraction as F
import unittest

import numpy as np

from certify_math import Q,H,relative,exact,remap,combine
from quadratic import N,P,RIDGE


class Projection(unittest.TestCase):
    def test_exact(self):
        # Four binary rows in two groups. X'X+4I=[[6,2],[2,8]].
        s = np.array([[0,2],[2,2]])
        b = np.array([1,2])
        for p in range(-5,6):
            for q in range(-5,6):
                w = np.array([p,q])*(Q//8)
                a = np.array([[6,2],[2,8]])@w
                obj,u,v,limit,coef = exact(w,b,a,s,bias=1)
                self.assertLess(limit,2**53)
                opt = 1-F(8-8+24,2*44)
                self.assertLessEqual(opt,obj)
                self.assertLessEqual(obj-opt,v)
                self.assertLessEqual(v,u)
                self.assertLess(v-(obj-opt),F(1,10**18))
                self.assertEqual(len(coef),2)
                self.assertEqual(H,2**36)

    def test_reject(self):
        s = np.array([[0,2],[2,2]])
        b = np.array([1,2])
        for v in (np.array([1.,.5]),np.array([2**52,0]),np.array([np.inf,0])):
            with self.assertRaises(ValueError):
                exact(v,b,b,s,bias=1)
        with self.assertRaises(ValueError):
            exact(b,b,np.full(2,100),s,bias=1)
        with self.assertRaises(ValueError):
            exact(b,b,b,np.array([[5,2],[2,2]]),bias=1)
        self.assertEqual(relative(F(101),F(1))["passes"],[100])
        self.assertIsNone(relative(F(1),F(1))["relative"])

    def test_whitening(self):
        rng = np.random.default_rng(26)
        s = rng.integers(0,31,size=(P,6)).astype(float)
        s[N] = 30
        s[:,3] = s[:,2]
        g = np.linalg.inv(s.T@s+RIDGE*np.diag(s[N]))
        r = rng.normal(size=(P,9))
        op = remap(s)
        np.testing.assert_allclose(op(r).T@op(r),r.T@(r-s@(g@(s.T@r))),atol=1e-7)
        v = combine(r[:,:-1],2*r[:,:-1],r[:,-1],op)
        self.assertLess(np.linalg.norm(op(2*v-r[:,-1])),np.linalg.norm(op(r[:,-1])))
