from unittest import TestCase
import numpy as np
from ..analytic.bound import Table
from ..separate.choose import fit
from .direct import affine,directions,Compact


class Early(TestCase):
    def test_same(self):
        rng = np.random.default_rng(491)
        h = rng.normal(size=(76,12))
        gain = np.linspace(.1,2,12)
        bias = np.arange(12)/99
        a,c = affine(h,gain,bias)
        keys = [5,5,16,9,22,44]
        cols,trace = directions(a,c,keys,threshold=1.e4,cap=4)
        np.testing.assert_allclose(cols,fit(h*gain,c,keys)[4]["direction"],atol=1.e-6)
        self.assertEqual(trace["width"],[5]*5)
        short,record = directions(a,c,keys,threshold=-1.e4)
        self.assertEqual(record["width"],[5])
        np.testing.assert_array_equal(short[1],short[0])
        self.assertEqual(record["step"],[0]*len(keys))

    def test_sparse(self):
        rng = np.random.default_rng(81214)
        good = neg = 0
        for _ in range(80):
            n,d = 29,8
            h = rng.normal(size=(n,d))
            gain = rng.uniform(.7,1.3,size=d)
            bias = rng.normal(0,.4,d)
            a,c = affine(h,gain,bias)
            x = rng.normal(size=(12,d))
            eps = .05
            def final(z):
                centered = z-z.mean(1,keepdims=True)
                return (centered/np.sqrt(z.var(1,keepdims=True)+eps)*gain+bias)@h.T
            keys = rng.integers(0,n,size=4)
            columns,_ = directions(a,c,keys,threshold=3.,cap=4)
            full = Table(h,gain,bias,eps,columns,keys)
            idx = np.arange(len(x))%len(keys)
            z = final(x)
            _,bound,_ = full.bounds(x,z,idx,0)
            prev = np.full(len(x),np.inf)
            for width in (0,1,6,n-2):
                compact = Compact(a,c,eps,columns,keys,width)
                np.testing.assert_array_equal(full.valid,compact.valid)
                high,valid = compact.values(x,z,idx)
                self.assertTrue(np.all(high[valid]>=bound[valid]-1.e-9))
                self.assertTrue(np.all(high[valid]<=prev[valid]+1.e-6))
                prev[valid] = high[valid]
                y = final(x+columns[idx].astype(float)*high[:,None])
                row = np.arange(len(x)),keys[idx]
                own = y[row].copy()
                y[row] = -np.inf
                good += int(valid.sum())
                neg += int((valid&(compact.bias_floor[idx]<0)).sum())
                self.assertTrue(np.all((own-y.max(1))[valid]>=1.001-1.e-9))
        self.assertGreater(good,2000)
        self.assertGreater(neg,300)

    def test_refuse(self):
        h = np.eye(6)
        a,c = affine(h,np.ones(6),np.zeros(6))
        keys = [0,0,0]
        table = Compact(a,c,.02,np.stack([h[0],h[1],h.sum(0)]),keys,2)
        v,valid = table.values(h[:3],np.zeros((3,6)),np.arange(3))
        np.testing.assert_array_equal(valid,[True,False,False])
        self.assertTrue(v[0]>0 and not v[1:].any())
        for k in (-1,5):
            with self.assertRaises(ValueError):
                Compact(a,c,.02,h[:3],keys,k)
        for k in (-1,6):
            with self.assertRaises(ValueError):
                directions(a,c,[k])
        with self.assertRaises(ValueError):
            table.values(h[:1],np.zeros((1,7)),np.zeros(1,dtype=int))
