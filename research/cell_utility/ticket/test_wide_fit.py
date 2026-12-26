import unittest
import numpy as np
from scipy import sparse
from .wide_fit import counts,project,direct,errors,K,SIZE,WIDTH


class Fit(unittest.TestCase):
    def test_merge_and_projection(self):
        gen=np.random.default_rng(10)
        x=np.zeros((100,SIZE))
        y=np.tile(np.arange(K),10)
        x[np.arange(len(y)),y]=.5
        x[:,-1]=1
        x[:,1024:1034]=gen.integers(0,2,(100,10))
        z=sparse.csr_matrix(x)
        full=counts(z,y)
        for a,b,c in zip(full,counts(z[:66],y[:66]),counts(z[66:],y[66:]),strict=True):
            np.testing.assert_array_equal(a,b+c)
        b,w=direct(z,y,50,"all",41)
        self.assertEqual(b[1,0],.5*np.log1p(10/2))
        self.assertEqual(b[0,0],-b[1,0])
        self.assertEqual(b[1,9],0)
        self.assertTrue(np.all(b[100:1024]==0))
        self.assertEqual(w.shape,(49,10))
        self.assertTrue(np.isfinite(w).all())
        with self.assertRaises(ValueError):
            project(*counts(z[:5],y[:5]))

    def test_sparse_gradient(self):
        rng=np.random.default_rng(28)
        x=rng.normal(size=(12,27))
        x[x<.8]=0
        y=rng.normal(size=(12,K))
        p=(rng.normal(size=(27,WIDTH)),rng.normal(size=(WIDTH+1,K)))
        for a,b in zip(errors(x,y,*p),errors(sparse.csr_matrix(x),y,*p),strict=True):
            np.testing.assert_allclose(a,b,atol=1e-11)
