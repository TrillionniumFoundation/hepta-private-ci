from fractions import Fraction
import unittest
import numpy as np
from .rank import dyadic,proof


class Tests(unittest.TestCase):
    def test_rank(self):
        a = np.array([[2.,0.],[0.,.25],[0.,0.]])
        self.assertEqual(Fraction(proof(a)["inverse_bound"]),4)
        self.assertGreaterEqual(Fraction(proof(a,True)["inverse_bound"]),4)
        with self.assertRaises(ValueError):
            proof(a[:2],True)
        with self.assertRaises(ValueError):
            proof(a,approx=np.zeros((2,3)))

    def test_singular(self):
        a = np.array([[1.,2.],[2.,4.],[8.,16.]])
        with self.assertRaises(ValueError):
            proof(a)
        with self.assertRaises(ValueError):
            proof(np.array([[1.,0.],[1.,2.],[1.,4.]]),True)

    def test_exact(self):
        a = np.array([[-3.,.2],[1.e-60,.01]])
        n,q = dyadic(a)
        for p,b in zip(n.flat,a.flat,strict=True):
            self.assertIs(type(p),int)
            self.assertEqual(Fraction(p,q),Fraction(float(b)))
        with self.assertRaises(ValueError):
            dyadic(np.zeros((2,2),dtype=np.float32))
