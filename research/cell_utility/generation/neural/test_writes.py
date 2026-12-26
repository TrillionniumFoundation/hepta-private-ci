import unittest
import numpy as np
from ..data import project,VOCAB
from ..suffix import counts_by_order,keys
from .study import terms,edits,compare


class Write(unittest.TestCase):
    def test_full_distribution(self):
        panel = project([[(1,b"ababab"),(1,b"cc")],[(2,b"ababz")]])
        table = counts_by_order(np.unique(keys(panel),return_counts=True))
        q = (keys(panel)[:,None]>>9<<9)+np.arange(VOCAB)
        t = terms(table,q.ravel())
        n = np.random.default_rng(5).dirichlet(np.ones(VOCAB),len(q)).ravel()
        out = edits(t,n)
        for a in out.values():
            np.testing.assert_allclose(a.reshape(q.shape).sum(axis=1),1.)
            self.assertGreater(a.min(),0)
        self.assertTrue(np.all(t[2]>0))
        self.assertTrue(np.all(t[2]<=1.))

    def test_pair_unit(self):
        r = [dict(G=np.ones(4),R=np.zeros(4),N=np.full(4,j)) for j in (1,-2,1)]
        a = compare(r,1)
        self.assertTrue(a["G"]["passed"])
        self.assertFalse(a["N"]["passed"])
