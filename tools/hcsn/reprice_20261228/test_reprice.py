import itertools
import tempfile
from pathlib import Path
import unittest

import numpy as np

from .environment import cohort,T,DEN,LANES
from .policy import Changes,HAZARD,valuation,deltas,Compact
from .run import freeze,LOCK,SEEDS,advantage,rollout
from .physical import Readout,Journal


class TestPolicy(unittest.TestCase):
    def test_lock(self):
        self.assertEqual(freeze(),LOCK.read_bytes())
        self.assertEqual(len({v[0] for v in SEEDS.values()}),3)

    def test_delayed_observation(self):
        c = cohort(77,3,1)
        sequence = np.tile(np.arange(1,5,dtype="i1"),(9,T//4))
        for t in range(T):
            obs,*_ = c.frame(t,sequence[:,:t])
            expected = np.zeros_like(obs)
            for i in range(9):
                for s in range(t):
                    j = sequence[i,s]-1
                    if s+c.lag[i,j]+1==t:
                        expected[i,j] = 2*c.success[i,s,j]-1
            np.testing.assert_array_equal(obs,expected)
        with self.assertRaises(ValueError):
            c.frame(3,sequence)

    def test_unseen(self):
        from dataclasses import replace
        c = cohort(78,3,1)
        chosen = rollout(c,Compact("child",9))
        unseen = (chosen[:,:,None]!=LANES)|(np.arange(T)[None,:,None]+1+c.lag[:,None]>=T)
        changed = np.where(unseen,1-c.success,c.success)
        alternate = replace(c,rates=1-c.rates,success=changed)
        np.testing.assert_array_equal(chosen,rollout(alternate,Compact("child",9)))

    def test_mixture(self):
        seen = [1,-1,0,-1,1,1]
        for lag in (0,3,7):
            obj = Changes(1)
            for x in seen:
                p = obj.predict(np.full((1,4),float(x)),np.full((1,4),lag))
            total = weighted = 0.
            for path in itertools.product((0,1),repeat=len(seen)):
                a = b = mass = 1.
                for y,reset in zip(seen,path,strict=True):
                    if y:
                        mass *= (a if y>0 else b)/(a+b)
                        a += y>0
                        b += y<0
                    if reset:
                        a,b = 1.,1.
                    mass *= HAZARD if reset else 1-HAZARD
                weighted += mass*(a/(a+b))
                total += mass
            expected = .5+(weighted/total-.5)*(1-HAZARD)**lag
            self.assertLess(np.max(abs(p-expected)),1.e-13)

    def test_currency(self):
        c = cohort(79,3,1)
        chosen = np.argmax(np.concatenate([np.zeros((9,T,1)),c.legal],axis=2),axis=2).astype("i1")
        result,m = c.score(chosen)
        gross = fees = 0
        for i,row in enumerate(chosen):
            for t,j in enumerate(row):
                if j:
                    gross += c.success[i,t,j-1]*c.discount[i,j-1]
                    fees += c.price[i,t,j-1]
        self.assertEqual(sum(result),gross-fees)
        self.assertEqual(gross/DEN,m["gross"])
        self.assertEqual(fees/DEN,m["charged"])
        bad = np.ones_like(chosen)
        with self.assertRaises(ValueError):
            c.score(bad)

    def test_affine(self):
        g = np.random.default_rng(80)
        p,q,fee,d = g.random((4,160,4))
        a = valuation(p,q,fee,d)
        self.assertTrue((abs(a-(d*q-fee))<=.25*np.maximum(d-fee,0.)+1.e-15).all())
        z = deltas(q,fee,d)
        b = p-fee+z[:,:,0]*(p-.5)+z[:,:,1]
        self.assertLess(abs(a-b).max(),8.e-8)

    def test_gate(self):
        c = cohort(81,3,1)
        delta = np.ones(9,dtype=int)
        self.assertTrue(advantage(c,delta)["robust"])
        delta[0] = -4
        self.assertFalse(advantage(c,delta)["robust"])
        delta[:] = 0
        delta[2] = 1000
        self.assertEqual(advantage(c,delta)["worst_loo"],0.)

    def test_writer(self):
        try:
            from hepta.hia_agent_assembly import assemble_program
        except ImportError:
            self.skipTest("HIA compiler required")
        with tempfile.TemporaryDirectory() as tmp:
            core = Readout(tmp)
            x = np.full((3,4,1025),.25,dtype="<f4")
            a = np.full((3,4,2),-.5,dtype="<f4")
            journal = Journal(Path(tmp)/"raw",x,core)
            y = journal.apply(a)
            self.assertTrue((y[...,:-1]==.125).all())
            self.assertTrue((y[...,-1]==-.25).all())
            self.assertEqual(journal.receipt()["words"],24600)
