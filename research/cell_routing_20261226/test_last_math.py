"""Independent comparisons for the last projection and its normalized derivative."""
import json
import unittest

import numpy as np

from last_math import (Plane,augment,batch,contrasts,loss_grad,probabilities,
                       rms,solve)
from open_decoder import BASE


class Projection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(661)
        cls.h = rng.normal(0,1,(60,23))
        cls.r = rng.normal(0,1,(60,17))
        cls.letters = rng.normal(0,.25,(5,17))
        cls.norm = rng.normal(0,1,17)
        cls.a = rng.integers(0,5,len(cls.h))
        cls.protected = rng.normal(0,1,(7,23))
        cls.t = rng.normal(0,.4,(23,4))
        cls.p = Plane.from_initial(cls.letters,cls.norm,1e-5,cls.h,cls.r)

    def materialized(self,t):
        z = self.r+self.h@self.p.delta(t).T
        return (z*self.norm/rms(z,self.p.eps))@self.letters.T

    def test_logits(self):
        x,y,inner = self.p.project(self.h,self.r)
        self.assertAlmostEqual(np.mean(np.sum(x*x,axis=1)),16)
        for a in (0,1,10,100):
            t = self.t*a
            full = self.materialized(t)
            log,den,_ = self.p.normalized(y,inner,x@t)
            np.testing.assert_allclose(full[:,:4]-full[:,4:],log,rtol=1e-10,atol=1e-10)
            np.testing.assert_allclose(probabilities(full),probabilities(augment(log)),atol=1e-10)
            for i in range(16):
                allow = [j for j in range(4) if i&(1<<j)]+[4]
                a1 = full[:,allow].argmax(axis=1)
                a2 = augment(y+x@t)[:,allow].argmax(axis=1)
                self.assertTrue(np.array_equal(a1,a2))
        self.assertEqual(np.linalg.matrix_rank(self.p.delta(t)),4)

    def test_derivative(self):
        x,y,inner = self.p.project(self.h,self.r)
        def independent(t):
            s = self.materialized(t)
            lse = np.logaddexp.reduce(s,axis=1)
            return float((lse-s[np.arange(len(s)),self.a]).mean()+.001*np.sum(t*t))
        t = self.t.copy()
        loss,g = loss_grad(self.p,x,y,inner,self.a,t)
        self.assertAlmostEqual(loss,independent(t),places=11)
        for j in np.ndindex(t.shape):
            old = t[j]
            t[j] = old+1e-5
            hi = independent(t)
            t[j] = old-1e-5
            lo = independent(t)
            t[j] = old
            self.assertLess(abs((hi-lo)/2e-5-g[j]),1e-8)

    def test_prefixes_and_anchors(self):
        z = np.vstack([self.protected,self.protected[0]])
        values,res = solve(self.p,self.h,self.r,self.a,z,True,False)
        self.assertLess(res["prefix_error"],1e-10)
        self.assertLess(np.max(np.abs(z@values["guarded"])),1e-10)
        self.assertGreater(np.max(np.abs(z@values["direct"])),1e-5)
        x,y,_ = self.p.project(self.h,self.r)
        desired = contrasts(self.a)-y
        # Solve on the null space expressed by an independent complete basis.
        _,_,vt = np.linalg.svd(self.protected,full_matrices=True)
        u = vt[len(self.protected):].T
        candidate = u@batch(x@u,desired)
        np.testing.assert_allclose(candidate,values["guarded"],rtol=1e-10,atol=1e-10)
        p = np.linalg.solve(x.T@x+4*np.eye(x.shape[1]),x.T@desired)
        np.testing.assert_allclose(p,values["direct"],rtol=1e-10,atol=1e-10)

    def test_empty_and_bad(self):
        values,res = solve(self.p,self.h[:0],self.r[:0],[],self.protected,True,False)
        self.assertTrue(all(not a.any() for a in values.values()))
        self.assertEqual(res["prefix_error"],0.)
        with self.assertRaises((ValueError,np.linalg.LinAlgError)):
            Plane.from_initial(self.letters*0,self.norm,1e-5,self.h,self.r)
        with self.assertRaises(ValueError):
            self.p.delta(self.t.T)
        with self.assertRaises(ValueError):
            contrasts([5])

    def test_anchors(self):
        data = json.loads((BASE/"last_prompts.json").read_bytes())
        self.assertEqual(len(data["anchor"]),16)
        self.assertEqual(len(data["held"]),16)
        self.assertEqual(len(set(data["anchor"]+data["held"])),32)
