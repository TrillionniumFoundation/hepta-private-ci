import unittest

import numpy as np

from propagate_verify import paths,measure


class Withdrawals(unittest.TestCase):
    def test_complete_rebuild(self):
        rng = np.random.default_rng(53923)
        for n in (2,5,9):
            u = rng.integers(-3,4,(3*n,10))
            y = rng.integers(0,2,len(u))
            groups = np.arange(len(u)).reshape(n,-1)
            ref,raw,prop = paths(u,y,groups,False)
            for j in range(n):
                x = np.zeros(u.shape[1])
                for k,g in enumerate(groups):
                    if j!=k:
                        x += np.linalg.lstsq(u[g],y[g]-.5-u[g]@x,rcond=None)[0]
                np.testing.assert_allclose(x,ref[j],atol=1e-12)
            np.testing.assert_allclose(ref,prop,atol=1e-12)
            np.testing.assert_allclose(ref[-1],raw[-1],atol=1e-12)
            impact = measure(u,ref,[raw,prop],np.arange(len(y))>=n)
            self.assertFalse(impact[1]["flips"].any())
            self.assertGreater(impact[0]["words"].sum(),0)

    def test_only_orthogonal_updates(self):
        x = np.eye(4,dtype=np.int64)
        y = np.array([1,0,1,1])
        for mode in (True,False):
            ref,naive,prop = paths(x,y,np.arange(4)[:,None],mode)
            np.testing.assert_array_equal(naive,ref)
            np.testing.assert_array_equal(ref,prop)

    def test_rounding_residual(self):
        rng = np.random.default_rng(5199)
        u = rng.integers(-2,3,(13,10))
        y = rng.integers(0,2,len(u))
        ref,raw,prop = paths(u,y,np.arange(len(y))[:,None],True)
        self.assertTrue(np.any(np.rint(ref*2**24)!=np.rint(prop*2**24)))
        self.assertLess(np.max(abs(ref-prop)),1e-5)
        np.testing.assert_array_equal(raw[-1],ref[-1])
