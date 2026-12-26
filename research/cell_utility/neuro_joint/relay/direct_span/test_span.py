from unittest import TestCase

import numpy as np

from ..direct_line.solver import initial
from ..direct_line.wire import Ledger,wire_plan
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .basis import NAMES,axes,basis
from .solver import small,solve
from .wire import cost,largest,pack,payload,unpack


class TestSpan(TestCase):
    def test_widths(self):
        self.assertEqual(cost(26),13587)
        for d in range(66):
            self.assertEqual(largest(cost(d)),d)
            self.assertEqual(largest(cost(d)-1),d-1)
            for kind in NAMES:
                e = axes(kind,d)
                np.testing.assert_allclose(e.T@e,np.eye(d),atol=1e-13)
                t,n = basis(np.zeros(N),kind,d)
                self.assertEqual(n,d)
                self.assertTrue((t[:,-1]==0).all())
                _,rank = basis(np.eye(1,N,320).reshape(-1),kind,d)
                self.assertEqual(rank,d+1)

    def test_packet(self):
        rng = np.random.default_rng(271019)
        for d in (0,1,26,65):
            a = rng.integers(0,2,(512,d+1)).astype(float)
            a[:,-1] = rng.normal(size=len(a))
            g,h = a.T@a,a.sum(axis=0)
            raw = pack(g,h)
            self.assertEqual(len(raw),payload(d))
            gg,hh = unpack(raw,d)
            np.testing.assert_array_equal(g,gg)
            np.testing.assert_array_equal(h,hh)
            with self.assertRaises(ValueError):
                unpack(raw[:-1],d)
            with self.assertRaises(ValueError):
                unpack(bytes([255])*len(raw),d)

    def test_repair_and_rank(self):
        beta,repairs,minimum = small(np.diag([-1.,7.]),np.ones(2),np.eye(2),2)
        self.assertEqual(repairs,1)
        self.assertEqual(minimum,-1.)
        np.testing.assert_allclose(beta,[.25,1/11])
        beta,_,_ = small(np.zeros((1,1)),np.zeros(1),np.zeros((N,1)),0)
        self.assertEqual(beta[0],0.)

    def test_joint_fit(self):
        rng = np.random.default_rng(7410193)
        x = np.zeros((48,N-1),np.float32)
        x[:,:64] = rng.integers(0,2,(48,64))
        x[:,64:89] = rng.uniform(-.25,.25,(48,25))
        y = rng.integers(0,2,len(x)).astype(np.float32)
        rows = partition(x,y,np.repeat(np.arange(8),6))
        center = solve_model(stats(x,y))[0]
        anchor = initial(rows,Ledger(wire_plan(8,8,False,20000)),8,False)[0][0]
        for d in (0,1,26,65):
            for kind in NAMES:
                cap = cost(d)
                model,r,_ = solve(rows,cap,center,anchor,kind,d)
                self.assertEqual(r["spent"],cap)
                self.assertLessEqual(r["gap"],r["anchor_gap"]+1e-10)
                self.assertLessEqual(r["actual_delta"],r["upper_delta"])
                if not r["accepted"]:
                    self.assertEqual(model.tobytes(),anchor.tobytes())
                self.assertIsNone(solve(rows,cap-1,center,anchor,kind,d)[0])
