from types import SimpleNamespace
from unittest import TestCase

import numpy as np

from ..model import initialize
from ..native_edit.native import Native
from ..native_edit.update import execute
from .session import MODES,START,Session,emit,labels,model_bytes,unpack
from .transport import Cluster


class Feedback(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = Native()
        cls.p = {k:v.astype(float) for k,v in initialize(52,2,True,dtype=np.float32).items()}
        cls.hi = np.full((7,5),.31)
        rng = np.random.default_rng(583)
        x = rng.uniform(-.02,.02,(603,320)).astype(np.float32)
        x[:,:64] = rng.integers(2,size=(603,64))
        y = rng.integers(2,size=603).astype(np.float32)
        cls.data = SimpleNamespace(x=x,y=y)
        cls.sizes = [520,8,9,10,11,12,14,19]
        cls.groups = np.split(np.arange(len(y)),np.cumsum(cls.sizes)[:-1])

    def test_state(self):
        p = [unpack(model_bytes(self.p,self.hi,i),i) for i in range(8)]
        root = Session(self.native,p[0],START.pack(0,0,*self.sizes))
        with self.assertRaises(ValueError):
            root.feedback(b"unbound")
        x = self.data.x[:512]
        packets = [emit(x[:,i::8],p[i]) for i in range(1,8)]
        with self.assertRaises(ValueError):
            root.predict(x[:,::8],packets[:-1])
        raw = root.predict(x[:,::8],packets)
        reply = labels(raw,self.data.y[:512])
        with self.assertRaises(ValueError):
            root.predict(x[:,::8],packets)
        for bad in (reply[:-1],reply+b"x",bytes([reply[0]^1])+reply[1:]):
            with self.assertRaises(ValueError):
                root.feedback(bad)
        self.assertEqual(root.feedback(reply),b"")
        self.assertTrue((root.published==0).all())
        with self.assertRaises(ValueError):
            root.feedback(reply)
        with self.assertRaises(ValueError):
            root.withdraw()

    def test_live(self):
        with Cluster() as cluster:
            cluster.load(1,self.p,self.hi)
            for mode in MODES:
                states,_ = execute(self.native,self.data,self.groups,self.p,self.hi,mode)
                for skip in (False,True):
                    cluster.begin(mode,skip,self.sizes)
                    for j,g in enumerate(self.groups):
                        if skip and j==3:
                            continue
                        for i in range(0,len(g),512):
                            ix = g[i:i+512]
                            prob,beta,ledger = cluster.batch(self.data.x[ix],lambda:self.data.y[ix],
                                                           i+512>=len(g))
                            self.assertEqual(ledger["labels"],(len(ix)+7)//8)
                            if j==0:
                                np.testing.assert_array_equal(prob[:,0],prob[:,1])
                    np.testing.assert_allclose(beta,states["removed" if skip else "complete"],
                                               atol=1e-7,rtol=0.)
                    if mode=="mixed" and not skip:
                        removed,cost = cluster.withdraw()
                        self.assertEqual(cost,1969)
                        np.testing.assert_allclose(removed,states["removed"],atol=1e-7,rtol=0.)
