from unittest import TestCase

import numpy as np

from ..gradient_bounds.protocol import run
from ..model import initialize
from ..reduction.range.codecs import bounds
from ..reduction.tree import parts
from .client import Cluster,pair
from .frames import (CENTRAL,COMPRESSED,FULL,HEADER,INITIAL,MAGIC,SINGLE,
                     model_bytes,receive,transmit,unpack_model)


class Local(TestCase):
    def test_frames(self):
        left,right = pair()
        with left,right:
            transmit(left,9,3,INITIAL,0,8,b"example")
            v,s,k,n,raw = receive(right,0,version=9,seq=3,kinds=(INITIAL,),n=8)
            self.assertEqual((v,s,k,n,raw),(9,3,INITIAL,8,b"example"))
        for fields in ((8,3,INITIAL,0,8),(9,2,INITIAL,0,8),(9,3,FULL,0,8),
                       (9,3,INITIAL,1,8),(9,3,INITIAL,0,9)):
            left,right = pair()
            with left,right:
                transmit(left,*fields)
                with self.assertRaises(ValueError):
                    receive(right,0,version=9,seq=3,kinds=(INITIAL,),n=8)
        for raw in (b"",b"short",HEADER.pack(MAGIC,9,3,INITIAL,0,8,5)+b"ab"):
            left,right = pair()
            with right:
                left.sendall(raw)
                left.close()
                with self.assertRaises(EOFError):
                    receive(right,0,version=9,seq=3,kinds=(INITIAL,),n=8)
        left,right = pair()
        with left,right:
            right.settimeout(.01)
            with self.assertRaises(TimeoutError):
                receive(right,0,kinds=(INITIAL,))

    def test_model(self):
        p = initialize(51,2,True,dtype=np.float32)
        for i in range(9):
            raw = model_bytes(p,i)
            self.assertEqual(len(raw),6536 if i==8 else (1000 if i==0 else 813))
            got = unpack_model(raw,i)
            np.testing.assert_array_equal(got["w"],p["w"] if i==8 else p["w"][i::8])
            for broken in (raw+b"x",raw[:-1]):
                with self.assertRaises(ValueError):
                    unpack_model(broken,i)

    def test_roundtrip(self):
        rng = np.random.default_rng(3888)
        with Cluster() as cluster:
            for version in (1,2):
                p = initialize(51+version,2,True,dtype=np.float32)
                p = {k:x.astype(float) for k,x in p.items()}
                cluster.load(version,p)
                for n in (512,313,32,1):
                    x = np.zeros((n,320),np.float32)
                    if version==1:
                        x[:,:64] = rng.integers(2,size=(n,64))
                    central,_,_ = cluster.request(x,CENTRAL)
                    full,_,_ = cluster.request(x,FULL)
                    limited,record,_ = cluster.request(x,COMPRESSED if n>1 else SINGLE)
                    power = bounds(p["w"])[1]
                    expected,ledger = run(parts(x.astype(float),p)[1],power,p,(35 if n>1 else 40)*n)
                    np.testing.assert_array_equal(full,central)
                    np.testing.assert_array_equal(limited,expected)
                    self.assertEqual(record["inner"],ledger["debit"])
        self.assertEqual(cluster.cost["1"],dict(central=6576,distributed=7011))
