"""Independent scalar rational oracle and regression cases for the line controller."""
from fractions import Fraction
import unittest

import numpy as np
from .exact_admission import confirm
from .plasticity import NativeGate,Q


def oracle(a,b,x,y,p,penalty,budget,tol):
    def n(k):
        return Fraction.from_float(float(k))
    def dot(v,r):
        return sum(n(i)*n(j) for i,j in zip(v,r,strict=True))
    def loss(w):
        return sum((dot(key,row)-n(answer))**2
                   for key,want in zip(x,y,strict=True)
                   for row,answer in zip(w,want,strict=True))
    size = sum((n(i)-n(j))**2 for i,j in zip(a.flat,b.flat,strict=True))
    max_shift = max((abs(dot(k,u)-dot(k,v)) for k in p for u,v in zip(a,b,strict=True)),default=0)
    return dict(budget=size<=n(budget)**2,protection=max_shift<=n(tol),
                improvement=loss(b)+n(penalty)*size<loss(a))


class Checks(unittest.TestCase):
    def test_ulp(self):
        t = np.array([[1,2.**-30]],np.float32)
        for p,b,e,which in [(np.empty((0,2)),1.,0.,'budget'),(t,2.,1.,'protection')]:
            a = np.zeros_like(t)
            applied,r = NativeGate().edit(a,t,np.eye(2),t.T,p,budget=b,tolerance=e)
            self.assertFalse(r['trials'][0]['exact'][which])
            self.assertEqual(r['fraction_q24'],Q//2)
            self.assertTrue(all(oracle(a,applied,np.eye(2),t.T,p,0.,b,e).values()))

    def test_strict_gain(self):
        w = np.array([[0.,0.]],np.float32)
        y = np.array([[1.],[1.]])
        b = np.array([[1.,1.]],np.float32)
        r = confirm(w,b,np.eye(2),y,w,penalty=1,budget=2,tolerance=0)
        self.assertEqual(r,dict(budget=True,protection=True,improvement=False))

    def test_zero_and_tiny(self):
        t = np.nextafter(np.float32(0),np.float32(1))
        w,b = np.zeros((1,1),np.float32),np.array([[t]],np.float32)
        key = np.array([[np.nextafter(0.,1.)]])
        r = confirm(w,b,key,key,key,budget=0,tolerance=0,penalty=0)
        self.assertEqual(r,dict(budget=False,protection=False,improvement=True))

    def test_rational_properties(self):
        rng = np.random.default_rng(256232)
        for i in range(128):
            a,b = [rng.normal(size=(2,4)).astype(np.float32) for _ in range(2)]
            x,y,p = [rng.normal(size=shape) for shape in ((3,4),(3,2),(i%4,4))]
            k,limit,epsilon = rng.random(3)*[.2,5,5]
            measured = confirm(a,b,x,y,p,penalty=float(k),budget=float(limit),tolerance=float(epsilon))
            self.assertEqual(measured,oracle(a,b,x,y,p,k,limit,epsilon))
