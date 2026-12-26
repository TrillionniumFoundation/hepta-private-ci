import unittest

import numpy as np

from . import verify


class Endpoints(unittest.TestCase):
    def test_bruteforce(self):
        rng=np.random.default_rng(4)
        x=rng.integers(-20,21,size=(24,15,7))
        y=rng.integers(-2,3,size=x.shape)
        lower,upper=verify.requirements([x],[y])
        i,j=np.triu_indices(7,1)
        sign=np.sign(y[:,:,i]-y[:,:,j])
        for t in range(41):
            q=np.full(len(x),t,np.int64)
            z=x-t*np.arange(7)
            paid=verify.price(q)
            status=((paid>=lower)&(paid<=upper)).all(axis=2)
            score=np.sign(z[:,:,i]-z[:,:,j])
            strict=((score==sign)|(sign==0)).all(axis=(1,2))
            winners=(z.argmax(axis=2)==y.argmax(axis=2)).all(axis=1)
            exact=(score==sign).all(axis=(1,2))
            self.assertTrue(np.array_equal(status,np.stack([strict,winners,strict&winners,exact])))

    def test_bad_endpoint(self):
        lo=np.zeros((2,6),np.int64)
        hi=np.full_like(lo,5)
        row=np.array([[0,0,0],[0,0,0]])
        valid=np.ones(2,dtype=bool)
        p=np.array([0,1])
        out=verify.endpoints(lo,hi,row,valid,p)
        self.assertEqual(out["ok"],2)
        self.assertEqual(out["unchanged"],1)
        with self.assertRaises(Exception):
            verify.endpoints(lo,hi+1,row,valid,p)
