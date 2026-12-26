from unittest import TestCase
import numpy as np

from . import polish as a


class Perturb(TestCase):
    def test_recomputation(self):
        x=np.arange(64,dtype=np.int64)-32
        laws=np.arange(1,769,dtype=float).reshape(12,64)
        laws=laws/laws.sum(axis=1)[:,None]
        origin,delta,ix,shift=a.proposals(laws,x,[-1,1])
        for k in [5,17,30,98]:
            moved=x.copy()
            moved[ix[k]]+=shift[k]
            fresh=a.proposals(laws,moved,[1])[0]
            np.testing.assert_allclose(fresh,origin+delta[k],rtol=1e-14)
        for pairs in (False,True):
            chosen,cell,shift=a.closest(laws,x,[-1,1],pairs)
            self.assertEqual(len(set(cell[chosen])),1+int(pairs))

    def test_endpoints(self):
        rows=np.ones(24)
        baseline=a.capacities(rows)
        for pos in range(24):
            altered=rows.copy()
            altered[pos]=2
            self.assertGreater(a.capacities(altered),baseline)
