from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from . import native as n

s=n.s


def synthetic():
    rng=np.random.default_rng(20261226)
    matrix=rng.integers(0,2,size=(80,s.w.N),dtype=np.int32)
    label=rng.integers(0,2,size=80,dtype=np.int32)
    states=[]
    for start in (0,1,3,8,8,11,8,3,1,0):
        x=matrix[start:start+60]
        y=label[start:start+60]
        states.append(np.r_[(x.T@x)[s.TRI],x.T@y])
    states=np.asarray(states,dtype=np.int64)
    deltas=states.copy()
    deltas[1:]-=states[:-1]
    return deltas.astype("<i2"),states


class Native(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory()
        cls.lib,_=n.build(Path(cls.temp.name))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_multiple(self):
        deltas,states=synthetic()
        reference=None
        for kind in n.METHODS:
            out,times=n.execute(self.lib,kind,deltas,states)
            heads=out["q"][:,5,:]
            if reference is None:
                reference=heads
            self.assertTrue(np.array_equal(heads,reference))
            self.assertEqual(out["code"][4,5],-2)
            for head,row in zip(heads,states,strict=True):
                h,b=s.unpack(row)
                solution=np.linalg.solve(h.astype(float),b.astype(float))
                self.assertTrue(np.array_equal(head,np.rint(s.Q*solution)))
            self.assertGreater(times["cpu"]["apply"],0)
            if kind=="woodbury":
                self.assertEqual(out["rank"].tolist(),[-1,2,4,10,-1,6,6,10,4,2])

    def test_tie(self):
        raw=np.zeros((1,s.w.SIZE),dtype="<i2")
        raw[0,0]=2757
        raw[0,1]=1
        raw[0,s.w.N]=12149
        raw[0,-s.w.N]=1
        out,_=n.execute(self.lib,"chol",raw,raw.astype(np.int64))
        self.assertEqual(out[0]["fallback"],3)
        self.assertEqual(out[0]["code"][5],-3)
        self.assertEqual(tuple(out[0]["q"][5,:2]),(6076,0))

    def test_overflow_controls(self):
        raw=np.zeros(s.w.SIZE,dtype="<i2")
        q=np.zeros(s.w.N,dtype="<i4")
        f=np.zeros_like(q)
        def check():
            return self.lib.check_bound(raw.ctypes.data,q.ctypes.data,f.ctypes.data)
        self.assertEqual(check(),0)
        f[0]=1<<27
        self.assertEqual(check(),102)
        f[0]=0
        q[0]=1
        self.assertEqual(check(),104)
        raw[:-s.w.N]=32767
        q[:]=8*s.Q
        self.assertEqual(check(),103)
        q[0]=-(1<<31)
        self.assertEqual(check(),101)
        raw[0]=-1
        self.assertEqual(check(),-1)
