from unittest import TestCase

import numpy as np

from ...corpus import Corpus
from ...model import initialize,sigmoid
from ..tree import limits,parts,quantized
from .adapt import LEDGER,GD,assignment,closed,run,star


class Edit(TestCase):
    def setUp(self):
        rng = np.random.default_rng(13)
        ids = np.arange(480)//5
        self.data = Corpus(rng.normal(size=(len(ids),320)).astype(np.float32),
                           rng.integers(0,2,len(ids)).astype(np.float32),
                           ids,np.arange(96)%2,np.array([]),{})
        self.groups = assignment(self.data)
        self.p = initialize(99,2,True,dtype=np.float64)
        self.hi = limits(parts(self.data.x.astype(float),self.p)[1])

    def test_same_star(self):
        data = self.data
        a,b,c,h = star(data.x,self.p,self.hi,"pair")
        _,v = parts(data.x.astype(float),self.p)
        z = quantized(v,self.p,self.hi,8)[0]
        np.testing.assert_array_equal(z,c)
        np.testing.assert_array_equal(sigmoid(z),b)
        self.assertEqual(a.shape,(len(b),241))
        np.testing.assert_allclose(h@np.r_[self.p["o"],self.p["r"]],z,atol=1e-13)

    def test_fold(self):
        self.assertEqual([len(t) for t in self.groups],[30]*8)
        self.assertEqual(len(set(self.data.ids[np.concatenate(self.groups)])),48)
        for t in self.groups:
            self.assertEqual(len(set(self.data.ids[t])),6)

    def test_survivors(self):
        rows = np.concatenate(self.groups[:3]+self.groups[4:])
        take = self.data.x[rows]
        for mode in LEDGER:
            states,_ = closed(self.data,self.groups,self.p,self.hi,mode)
            x,q,_,_ = star(take,self.p,self.hi,mode)
            target = np.linalg.solve(x.T@x+4*np.eye(x.shape[1]),x.T@(self.data.y[rows]-q))
            np.testing.assert_allclose(states["removed"],target,rtol=0.,atol=1e-12)
            np.testing.assert_allclose(states["removed"],states["clean"],rtol=0.,atol=1e-12)

    def test_forget_gradient_state(self):
        for mode in GD:
            x,_,usage = run(self.data,self.groups,self.p,self.hi,mode)
            self.assertEqual(usage["pass_bytes"],240*(280 if mode=="full" else 35))
            self.assertEqual(usage["replay_updates"],7)
            self.data.y[self.groups[3]] = 1-self.data.y[self.groups[3]]
            other,_,_ = run(self.data,self.groups,self.p,self.hi,mode)
            a,b = x["removed"],other["removed"]
            if mode=="full":
                for k in a:
                    np.testing.assert_array_equal(a[k],b[k])
            else:
                np.testing.assert_array_equal(a,b)
