import json
import tempfile
import unittest

import numpy as np
from .kernels import Native, Q,F,N,sha
from .lock import PUB,bits,gate


class IntegerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.h=Native(cls.temp.name)
        cls.data=json.loads((PUB/"LOCK.json").read_bytes())
        cls.v=np.array(cls.data["weights"],dtype="<u8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_repair(self):
        a=self.v.astype("<i8")
        for i,b,c in self.data["corrections"]:
            self.assertEqual(c,a[i])
            a[i]=b
        self.assertEqual(a.sum(),Q+1)
        self.assertEqual(sha(self.h.repair(a,self.v.astype("<i8")-a).tobytes()),self.data["q24_le_u64"])
        with self.assertRaises(ValueError):
            self.h.repair(a,np.zeros_like(a))

    def test_nonnegative(self):
        d=np.zeros_like(self.v,dtype="<i8")
        i,j=np.argmin(self.v),np.argmax(self.v)
        d[i],d[j]=-1,1
        with self.assertRaises(ValueError):
            self.h.repair(self.v.astype("<i8"),d)

    def test_endpoints(self):
        x=bits(np.stack([np.zeros(N),np.ones(N)]))
        out=self.h.run(self.v,x)
        self.assertEqual(out.tolist(),[[0,0],[Q*F,Q]])

    def test_round_even(self):
        a=np.array([.5,1.5,2.5,3.5])/F
        self.assertEqual(bits(a).tolist(),[0,2,2,4])
        with self.assertRaises(ValueError):
            bits(np.array([np.nan]))

    def test_invalid(self):
        q=np.ones((1,N),dtype="<u8")
        for w,x in [(self.v[:-1],q),(self.v,q[:,:-1]),(self.v,q*(F+1)),(self.v+1,q)]:
            with self.assertRaises(ValueError):
                self.h.run(w,x)

    def test_gate(self):
        prior=self.v/Q
        x=np.array([np.ones(N),np.linspace(0.,1.,N)])
        w=self.v.astype("<i8")
        self.assertIsNotNone(gate(w,prior,x,x@prior))
        w[np.argmax(w)]-=1
        w[0]+=1
        self.assertIsNone(gate(w,prior,x,x@prior))

    def test_truncation(self):
        out=self.h.run(self.v,bits(np.full((1,N),.5)))
        self.assertEqual(int(out[0,0]),Q*F//2)
        self.assertLess(int(out[0,1]),Q//2)
