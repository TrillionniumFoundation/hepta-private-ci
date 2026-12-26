from unittest import TestCase

import numpy as np

from ..model import initialize
from ..split_residual.protocol import run
from ..reduction.range.codecs import bounds
from ..reduction.tree import parts
from ..transport.frames import CENTRAL,COMPRESSED,FULL,SINGLE
from .client import Cluster
from .codec import decode,encode


class Ingress(TestCase):
    def test_roundtrip(self):
        for width in (40,320):
            split = width//5
            x = np.zeros((13,width),dtype="<f4")
            empty = encode(x)
            self.assertEqual(len(empty),13*6*split//8)
            self.assertEqual(decode(empty,len(x),width).tobytes(),x.tobytes())
            x[0,0] = x[-1,split-1] = 1.
            x[0,split-1] = x[-1,0] = -0.
            x[0,split] = -0.
            x[0,-1] = np.finfo(np.float32).max
            x[1,split:] = np.finfo(np.float32).min
            x[-1,-1] = np.nextafter(np.float32(0),np.float32(1))
            x[-1,split] = -x[-1,-1]
            raw = encode(x)
            self.assertEqual(decode(raw,len(x),width).tobytes(),x.tobytes())
            x[:,split:] = -0.
            dense = encode(x)
            self.assertEqual(len(dense),13*134*split//8)
            self.assertEqual(decode(dense,len(x),width).tobytes(),x.tobytes())

    def test_malformed(self):
        for x in (-1.,.5,float("nan"),float("inf")):
            v = np.zeros((1,40),dtype="<f4")
            v[0,0] = x
            with self.assertRaises(ValueError):
                encode(v)
        for raw in (bytes(5),bytes(7),b"\x80\x80"+bytes(4),
                    bytes(2)+b"\x01"+bytes(7),bytes(5)+b"\x80",
                    bytes(5)+b"\x80"+np.float32(np.nan).tobytes()):
            with self.assertRaises(ValueError):
                decode(raw,1,40)

    def test_live(self):
        p = {k:x.astype(float) for k,x in initialize(2,2,True,dtype=np.float32).items()}
        power = bounds(p["w"])[1]
        rng = np.random.default_rng(489)
        with Cluster() as cluster:
            cluster.load(1,p)
            for n in (512,313,32,1):
                x = np.zeros((n,320),np.float32)
                x[:,:64] = rng.integers(2,size=(n,64))
                x[:,64:] = rng.uniform(-.01,.01,size=(n,256))
                x[:,::41] = -0.
                x[:min(17,n)] = 0.
                expected,row = run(parts(x.astype(float),p)[1],power,p,n*(40 if n==1 else 35))
                for mode in (CENTRAL,FULL,COMPRESSED if n>1 else SINGLE):
                    status,raw,_ = cluster.request(x,mode,False)
                    got,sparse,_ = cluster.request(x,mode,True)
                    self.assertLess(sparse["total"],raw["total"])
                    np.testing.assert_array_equal(got,status)
                    if mode==CENTRAL:
                        ref = status
                    elif mode==FULL:
                        np.testing.assert_array_equal(ref,status)
                    else:
                        np.testing.assert_array_equal(got,expected)
                        self.assertEqual(sparse["inner"],row["debit"])
