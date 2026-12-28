"""Mechanism checks on small constructed streams, distinct from the public score panel."""
import unittest
import numpy as np

from suffix_beam import single, sparse, beam
from suffix_evaluate import greedy
from suffix_inputs import LANG
from suffix_merge import direct
from suffix_route import Model, Circuit, advance


class SparseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(321)
        cls.prefix = rng.integers(0,6,(150,8))
        cls.sources = {l:direct([bytes(z) for z in rng.integers(i,i+4,(130,16),dtype=np.uint8)])
                       for i,l in enumerate(LANG)}
        cls.models = [Model(c) for c in cls.sources.values()]
        cls.net = Circuit(cls.sources)

    def test_scalars(self):
        h = np.zeros(len(self.prefix),np.int64)
        row = np.arange(len(h))
        for j,y in enumerate(self.prefix.T):
            for m in self.models:
                np.testing.assert_array_equal(single(m,h,j,y),m.predict(h,j)[row,y])
            h = advance(h,y)

    def test_sparse(self):
        routed,events,extra,calls = sparse(self.models,self.prefix)
        full,_ = greedy(self.net,1,self.prefix,np.zeros(len(routed),np.int64))
        np.testing.assert_array_equal(routed,full[4])
        np.testing.assert_array_equal(events.sum(axis=1),np.minimum(8,(routed>=0).sum(axis=1)+1))
        self.assertGreater(events[:,2].sum(),0)
        self.assertGreater(events[:,0].sum(),0)

    def test_tied_sources(self):
        # Uniform relabelling of Cells does not resolve a symbol tie.
        c = direct([bytes([k]*20) for k in range(5)])
        src = {l:c for l in LANG}
        prefix = np.full((10,8),20,dtype=np.int64)
        out,events,extra,calls = sparse([Model(c)]*3,prefix)
        expected,_ = greedy(Circuit(src),1,prefix,np.arange(10)%3)
        np.testing.assert_array_equal(out,expected[4])
        self.assertTrue((out[:,0]==0).all())
        self.assertTrue((events[:,2]>=1).all())

    def test_beam(self):
        for mixed in (True,False):
            first,risk,kept = beam(self.net,self.prefix,mixed)
            self.assertTrue((first<29).all() and (risk<29).all())
            self.assertTrue((np.diff(kept,axis=1)<=1e-13).all())
            for a,b in zip((first,risk,kept),beam(self.net,self.prefix[:5],mixed)):
                np.testing.assert_allclose(a[:5],b,rtol=1e-13,atol=1e-15)
            best,medoid,trace = beam(self.net,self.prefix,mixed,1)
            np.testing.assert_array_equal(best,medoid)
            self.assertTrue((trace[:,-1]<=kept[:,-1]+1e-14).all())


if __name__=="__main__":
    unittest.main()
