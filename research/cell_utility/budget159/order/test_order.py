from fractions import Fraction as F
from types import SimpleNamespace
from unittest import TestCase
import numpy as np
from .resident import head,encode,candidate
from .solve import solve,exclusion,MARGIN


class OrderTests(TestCase):
    def test_independent(self):
        a = np.eye(147)[:3]
        b = np.array([.1,-.2,.05])
        v,n,witness = solve(a,b,F(1),"dual")
        self.assertEqual(n,1)
        self.assertIsNone(witness)
        np.testing.assert_array_equal(v.ravel()[:3],[.1,0.,.05])
        v,n,_ = solve(a,b,F(1),"hinge")
        self.assertEqual(n,256)
        self.assertLess(float((b-a@v.ravel()).max()),MARGIN/2)

    def test_contradiction_and_sign(self):
        a = np.eye(147)[:2]
        a[1] = -a[0]
        b = np.array([.1,.1])
        v,n,dual = solve(a,b,F(1),"dual")
        self.assertTrue(exclusion(a,b,dual,F(1)))
        self.assertFalse(exclusion(a,-b,np.ones(2),F(1)))
        self.assertFalse(exclusion(a,b,np.array([1.,0.]),F(float(.1))))
        self.assertTrue(exclusion(a,b,np.array([1.,0.]),F(1,10)))

    def test_overlay(self):
        a = SimpleNamespace(network=dict(w2=np.zeros((4,48)),b2=np.arange(4,dtype=float)))
        a.network["w2"][0,0] = -0.
        before = head(a)
        v = np.zeros((3,49))
        self.assertEqual(encode(before,v,1),before)
        v[1,48] = .125
        new = candidate(a,encode(before,v,F(1,8)))
        self.assertEqual(head(a),before)
        self.assertEqual(new.network["b2"][1],1.125)
        self.assertEqual(head(candidate(new,before)),before)
        self.assertEqual(new.network["b2"][3],3.)
        with self.assertRaises(ValueError):
            encode(before,v,F(1,9))
        with self.assertRaises(ValueError):
            candidate(a,before[:-1])
