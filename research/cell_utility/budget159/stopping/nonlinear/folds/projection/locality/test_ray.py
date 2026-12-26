from fractions import Fraction
import unittest
import numpy as np
from .ray import bound,possible


class Tests(unittest.TestCase):
    def test_clock(self):
        h = np.array([[1.,3.],[4.,3.],[3.,1.]])
        x = np.eye(3)
        d = np.array([[1.,0.],[-2.,0.],[0.,.125]])
        v = np.eye(2)
        t,examples = bound(x,h,d,v,1)
        self.assertEqual(t,2)
        self.assertEqual([r["row"] for r in examples],[1,0])
        self.assertEqual(examples[0]["crossing"],"1/2")
        with self.assertRaises(ValueError):
            bound(x,h,np.zeros_like(d),v,1)
        with self.assertRaises(ValueError):
            bound(x,h*0.,d,v,0)

    def test_tie(self):
        v = np.eye(3)
        h = np.array([[2.,1.,-3.]])
        d = np.array([[0.,2.,1.]])
        k = np.ones((1,1))
        for a,b in [(Fraction(1,2),True),(Fraction(49,100),False)]:
            self.assertEqual(possible(k,h,d,v,[1,2],a).tolist(),[[b,False]])

    def test_middle_winner(self):
        h = np.array([[2.,0.,1.1]])
        d = np.array([[-2.,2.,0.]])
        # The winning non-action changes at the ends. Token 2 can win inside.
        self.assertTrue(possible(np.ones((1,1)),h,d,np.eye(3),[2],Fraction(1))[0,0])
