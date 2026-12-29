import os
from pathlib import Path
import tempfile
import unittest
import numpy as np
from .native import Native,U
from .policy import Features,predict
from .forecast import ARMS


class TestNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=tempfile.TemporaryDirectory()
        cls.h=Native(cls.directory.name)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_write(self):
        rng=np.random.default_rng(29)
        for d in [1024,2048,2560]:
            w=rng.normal(size=d).astype("<f4")
            w[:3]=[-0.,0.,.5]
            backup=w.tobytes()
            probes={0,U}
            for bit in (20,21,22,23):
                k=((1<<bit)-U//2)//15
                probes.update(range(k-2,k+3))
            probes.update(map(int,rng.integers(U+1,size=100)))
            for p in probes:
                child=self.h.write(w,p)
                self.assertEqual(child[-1],(U//2+15*p)/2**24)
                self.assertEqual((w/16).tobytes(),child[:-1].tobytes())
            self.assertEqual(backup,w.tobytes())

    def test_estimate_before_update(self):
        for n in [2,6]:
            for mass in [1,2,U//2,U]:
                for high in [0,1,U//3,U-1,U]:
                    w=[mass,1]*(n//2)
                    p=[high,0]*(n//2)
                    val,s0=self.h.fold(w,p,0)
                    other,s1=self.h.fold(w,p,1)
                    self.assertEqual(val,other)
                    self.assertEqual(self.h.fold(w,p),(val,None))
                    self.assertEqual(val,mass*high//(mass+1))
                    self.assertEqual(s1[0],max(1,(mass*high+U-1)//U))
                    self.assertEqual(s0[0],max(1,mass-(mass*high)//U))

    def test_fail(self):
        w=np.ones(1024,dtype="<f4")
        for y in [True,0.,U+1,-1]:
            with self.assertRaises(ValueError): self.h.write(w,y)
        for v in [np.nan,np.inf,1.e-44]:
            w[0]=v
            with self.assertRaises(ValueError): self.h.write(w,0)
        for a,b,y in [([1],[1],1),([0,1],[1,2],None),([1,1],[1,U+1],1),
                      ([1,U+1],[1,2],0),([1,2],[1,2],True),([1,1],[1,2],2)]:
            with self.assertRaises(ValueError): self.h.fold(a,b,y)

    def test_all_four(self):
        y=(0,1)*8
        rows=[[v*U,(1-v)*U]+[U//2]*4 for v in y]
        r=[predict(self.h,rows,y,*args) for args in ARMS]
        self.assertEqual(r[2]["estimate"],r[3]["estimate"])
        self.assertGreater(r[0]["outer"][1],r[0]["outer"][0])
        self.assertLess(r[0]["estimate"],r[1]["estimate"])

    @unittest.skipUnless("HX_ROOT" in os.environ,"requires pinned upstream tree")
    def test_prefix(self):
        f=Features(Path(os.environ["HX_ROOT"]).resolve())
        y=(1,1,0,0)*4
        rows=f.all(y)
        for n in range(1,17):
            self.assertEqual(f.all(y[:n]),rows[:n])
        for v in [1,0]:
            pure=f.all((v,)*16)
            self.assertEqual([x[4] for x in pure],[v*U]*16)
        for bad in [(),(0,)*17,(True,),(-1,),(3,)]:
            with self.assertRaises(ValueError): f.all(bad)
