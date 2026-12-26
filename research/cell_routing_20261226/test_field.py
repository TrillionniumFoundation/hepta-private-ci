from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from argument_model import fit_order
from field_fit import regress,sparse,train
from field_message import CUES,extend,message,recode
from field_planes import Native,PLANES,CELLS,MASK,build,edit,outcomes
from test_argument import example


class Field(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        path = Path(cls.temp.name)/"index.so"
        build(path)
        cls.native = Native(path)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_aggregate(self):
        rng = np.random.default_rng(771)
        n = rng.integers(1,65,85)
        bound = np.r_[0,n.cumsum()]
        x = rng.integers(2,size=(n.sum(),64),dtype=np.uint8)
        v = message(x,bound)
        for i,m in enumerate(n):
            a,b = bound[i:i+2]
            t = v[a:b]
            z = x[a:b][:,CUES].sum(axis=0)
            np.testing.assert_array_equal(t[:,:6]@(1<<np.arange(6)),np.arange(m))
            np.testing.assert_array_equal(t[:,6:12]@(1<<np.arange(6)),np.full(m,m-1))
            self.assertTrue((t[:,16:24]==(z>0)).all() and (t[:,24:32]==(z>1)).all())
        with self.assertRaises(ValueError):
            message(x,np.array([0,len(x)]))

    def test_equivalence(self):
        d,_ = example()
        for f,prior in ((regress,"direct"),(train,"bp")):
            for (j,p),(k,q) in zip(f(d),fit_order(d,prior),strict=True):
                self.assertEqual(j,k)
                for a,b in zip(p,q,strict=True):
                    np.testing.assert_array_equal(a,b)
        extra = message(d.x,d.bound)
        for k in ("old","ordinal","pooled","both"):
            v = extend(d,extra,k)
            z,r = recode(v)
            self.assertEqual(r["n"],len(np.unique(v.x,axis=0)))
            for i,q in enumerate(z.x):
                np.testing.assert_array_equal((z.x==q).all(axis=1),(v.x==v.x[i]).all(axis=1))
        self.assertEqual(outcomes(d,(1,)).min(),2)
        with self.assertRaises(ValueError):
            outcomes(d,(1,1))

    def test_native_projection(self):
        rng = np.random.default_rng(811)
        for width in (64,96):
            x = rng.integers(2,size=(2048,width),dtype=np.uint8)
            v = np.zeros((len(x),96),np.uint8)
            v[:,:width] = x
            y = rng.integers(3,size=len(x),dtype=np.uint8)
            codes = self.native.keys(x)
            np.testing.assert_array_equal(codes,(v[:,MASK]*(1<<np.arange(16))).sum(axis=2))
            a = self.native.count(codes,y)
            b = np.zeros_like(a)
            for idx in range(PLANES):
                for choice in (0,1):
                    b[idx,:,choice] = np.bincount(codes[y==choice,idx],minlength=CELLS)
            np.testing.assert_array_equal(a,b)
            self.assertEqual(sparse(a)["bytes"],12*np.count_nonzero(b.sum(axis=2)))
            w = edit(a,4)
            np.testing.assert_array_equal(self.native.score(codes,w),w[np.arange(PLANES),codes].sum(axis=1))

    def test_invalid(self):
        k = np.zeros((3,PLANES),np.uint16)
        for q in (k[:,::-1],k[:,:2],k.astype(np.uint8)):
            with self.assertRaises(ValueError):
                self.native.count(q,np.array([1,0,1],np.uint8))
        with self.assertRaises(ValueError):
            self.native.count(k,np.array([1,2,3],np.uint8))
        with self.assertRaises(ValueError):
            self.native.score(k,np.full((PLANES,CELLS),1<<54,np.int64))
        with self.assertRaises(ValueError):
            edit(np.zeros((PLANES,CELLS,2),np.int64),1)


if __name__=="__main__":
    unittest.main()
