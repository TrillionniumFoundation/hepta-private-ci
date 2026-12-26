from fractions import Fraction as F
import json
from pathlib import Path
import unittest

import numpy as np

from e6_hard import closest, lower, PAD, TOL


class Minimum(unittest.TestCase):
    def test_known(self):
        a = np.array([[1.,0.],[0.,1.],[1.,1.]])
        b = np.array([1.,1.,3.])
        x,ids,lam,c = closest(a,b)
        np.testing.assert_allclose(x,[1.5,1.5],atol=PAD,rtol=0)
        self.assertEqual(ids,[2])
        self.assertTrue(F(9,4)-F(1,1<<44)<lower(a,b,ids,lam)<=F(9,4))
        self.assertRaises(ValueError,lower,a,b,ids,-lam)

    def test_drop(self):
        a = np.array([[1.,0.],[.5,.01]])
        b = np.array([1.,.9])
        x,ids,lam,c = closest(a,b)
        self.assertTrue(np.all(a@x>=b))
        self.assertEqual((ids,c["drops"]),([1],1))
        self.assertLessEqual(lower(a,b,ids,lam),sum(F(float(y))**2 for y in x)/2)

    def test_fail(self):
        self.assertRaises(ValueError,closest,np.array([[1.],[-1.]]),np.array([1.,1.]))
        self.assertRaises(ValueError,closest,np.zeros((1,2)),np.array([.1]))

    def test_feasible_replay(self):
        rng = np.random.default_rng(20261226)
        for _ in range(20):
            A = rng.normal(size=(40,7))
            ref = rng.normal(size=7)
            b = A@ref-rng.uniform(.01,.6,size=len(A))
            x,ids,lam,c = closest(A,b)
            self.assertTrue(np.all(A@x-b>=PAD-2*TOL))
            bound = lower(A,b,ids,lam)
            self.assertLessEqual(bound,sum(F(float(y))**2 for y in x)/2)
            self.assertLessEqual(bound,sum(F(float(y))**2 for y in ref)/2)

    def test_record(self):
        r = json.loads(Path(__file__).with_name("e6_hard.json").read_bytes())
        self.assertEqual(r["results"]["repair"],{"status":"no_anchor"})
        for k in ("wait","read","terminal"):
            m = r["results"][k]
            self.assertTrue(m["restored"] and m["changed"]==147)
            self.assertEqual(F(m["upper"])*2,F(m["squared_norm"]))
            self.assertLess(F(m["squared_norm"]),F(r["radius"])**2)
            self.assertEqual(float(F(m["upper"])-F(m["lower"])),m["gap"])
            self.assertTrue(0<=m["gap"]<5e-7)
            for name in ("anchor","safety"):
                self.assertEqual(m[name]["violated"],0)
                self.assertGreater(m[name]["minimum_slack"],PAD*.999)
