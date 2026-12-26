import numpy as np
from unittest import TestCase

from ..direct_shards.fit import stats,solve_model,train
from ..direct_shards.wire import quantize
from ..transport.client import pair
from ..transport.frames import receive,transmit
from .client import Cluster
from .protocol import BITS,FEATURES,MODES,Q,pack_rows,unpack_rows


class Check(TestCase):
    def test_labels(self):
        x = np.zeros((6,320),np.float32)
        y = np.array([1,1,0,0,1,1],np.float32)
        a = pack_rows(x,y)
        np.testing.assert_array_equal(unpack_rows(a,6)[1],y)
        for invalid in (a[:-1],a+bytes(1),bytes([255])+a[1:]):
            with self.assertRaises(ValueError):
                unpack_rows(invalid,6)

    def test_frames(self):
        for v,s,n in ((3,1,1),(4,2,1),(4,1,2)):
            a,b = pair()
            try:
                transmit(a,v,s,FEATURES,0,n,b"test")
                with self.assertRaises(ValueError):
                    receive(b,0,version=4,seq=1,kinds=(FEATURES,),n=1)
            finally:
                a.close()
                b.close()
        a,b = pair()
        a.sendall(bytes(6))
        a.close()
        try:
            with self.assertRaises(EOFError):
                receive(b,0,version=1,seq=1,kinds=(FEATURES,),n=1)
        finally:
            b.close()

    def test_spawn(self):
        rng = np.random.default_rng(2412928)
        ids = np.repeat(np.arange(16),5)
        x = np.zeros((len(ids),320),np.float32)
        x[:,:64] = rng.integers(0,2,(len(ids),64))
        x[:,64:] = rng.normal(scale=.01,size=(len(ids),256))
        y = rng.integers(0,2,len(ids)).astype(np.float32)
        beta = solve_model(stats(x,y))[0]
        models,record,_ = train(x,y,ids,[beta])
        with Cluster() as group:
            for mode in MODES:
                state,cost,_ = group.fit(x,y,ids,mode)
                np.testing.assert_array_equal(state,models["average" if mode=="model" else "merged"])
                self.assertEqual(cost["remote"],record["bytes"][mode])
                pred = []
                for row in (x[:50],x[50:]):
                    p,_,_ = group.predict(row)
                    pred.append(p)
                q,_,_ = group.flush(len(x))
                target = quantize(np.c_[np.ones(len(x)),x],BITS)@quantize(state,BITS)
                np.testing.assert_array_equal(q,target)
                np.testing.assert_array_equal(np.concatenate(pred),np.clip(q/(Q*Q),0.,1.))
