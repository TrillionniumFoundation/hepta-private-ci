from types import SimpleNamespace
from unittest import TestCase

import numpy as np

from ..model import initialize
from ..reduction.edit.compact.update import features
from .fit import packet_diff,residual
from .native import Native
from .update import ARMS,bp,execute,full_gradient


class NativeTrial(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = Native()

    def setUp(self):
        rng = np.random.default_rng(371)
        self.x = (rng.integers(-1,2,(1024,320))*.1).astype(np.float32)
        self.y = rng.integers(2,size=len(self.x)).astype(np.float32)
        self.p = initialize(34,2,True,dtype=float)
        self.hi = np.ones((7,5))*.3

    def test_encoding(self):
        z,y = self.native.features(self.x,self.p,self.hi)
        known,q = features(self.x,self.p,self.hi,"paired")
        self.assertEqual(packet_diff(self.native,self.x,self.p,self.hi),0)
        np.testing.assert_allclose(z,known,rtol=1e-6,atol=1e-7)
        np.testing.assert_allclose(y,q,rtol=1e-12,atol=1e-12)
        root,raw = self.native.emit(self.x,self.p["w"],self.hi/127)
        for invalid in (raw[:-1],b"\x80"+raw[1:]):
            with self.assertRaises(ValueError):
                self.native.expand(root,invalid,self.hi/127)
        with self.assertRaises(ValueError):
            self.native.emit(self.x,self.p["w"],np.zeros_like(self.hi))
        with self.assertRaises(ValueError):
            self.native.project_bp(self.x[:,:10],self.p["w"])
        with self.assertRaises(ValueError):
            self.native.gradient_bp(self.x,np.zeros((2,3,5)))

    def test_bp(self):
        p = {k:v.astype(np.float32) for k,v in self.p.items()}
        actual = bp(self.native,self.x,p,self.y)
        expected = full_gradient(self.x,p,self.y)
        for key in p:
            np.testing.assert_allclose(actual[key],expected[key],rtol=1e-4,atol=2e-7)

    def test_clean(self):
        data = SimpleNamespace(x=self.x,y=self.y)
        groups = np.split(np.arange(len(self.x)),8)
        observed = {}
        for mode in ARMS:
            states,clock = execute(self.native,data,groups,self.p,self.hi,mode)
            self.assertGreater(clock["combined"]["cpu"],clock["charged"]["cpu"])
            if "rebuilt" in states:
                np.testing.assert_allclose(states["removed"],states["rebuilt"],rtol=0.,atol=1e-10)
            observed[mode] = states["complete"]
        z,q = features(data.x,self.p,self.hi,"paired")
        pair = np.triu(z.T@z),z.T@(data.y-q)
        cert = residual(pair,observed["paired"],observed["mixed"])
        self.assertLessEqual(cert["difference"],cert["bound"])
