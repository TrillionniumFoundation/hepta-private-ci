from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from ..direct_socket.wire import TERMINAL
from ..model import check
from .protocol import ROUND,SCHEDULE,allocate,feedback,restore,start
from .reference import predict,replay,split
from .worker import predict as native


def synthetic():
    rng = np.random.default_rng(983215)
    ids = np.repeat(np.arange(32),np.repeat([1,24,2,25],8))
    x = np.zeros((len(ids),320),"<f4")
    x[:,:64] = rng.integers(0,2,(len(x),64))
    x[:,64:72] = rng.uniform(-.15,.15,(len(x),8))
    y = rng.integers(0,2,len(x)).astype("<f4")
    return split(x,y,ids)


class Streams(TestCase):
    def test_schedule(self):
        threshold = ROUND+SCHEDULE+TERMINAL
        self.assertEqual(threshold,6000)
        small = allocate(0,threshold-1)
        self.assertEqual(small["count"],0)
        exact = allocate(small["balance"],SCHEDULE+1)
        self.assertEqual((exact["count"],exact["balance"]),(1,0))
        self.assertEqual(allocate(0,threshold+ROUND)["count"],2)
        with self.assertRaises(ValueError):
            allocate(0,SCHEDULE-1)
        with self.assertRaises(ValueError):
            allocate(0,threshold+255*ROUND)

    def test_inputs(self):
        for n in (1,7,8,9,511,512):
            y = np.arange(n)%2
            payload = feedback(y,53)
            count,restored = restore(payload,n)
            self.assertEqual(count,53)
            self.assertTrue(np.array_equal(restored,y))
            for raw in (payload[:-1],payload+bytes([0])):
                with self.assertRaises(ValueError):
                    restore(raw,n)
            if n%8:
                with self.assertRaises(ValueError):
                    restore(payload[:-1]+bytes([128]),n)

    def test_prediction(self):
        rng = np.random.default_rng(8723)
        coeff = start()
        coeff[1:] = rng.normal(0.,.1,320)
        x = rng.normal(0.,1,(259,320)).astype("<f4")
        self.assertEqual(predict(x,coeff).tobytes(),native(x,coeff))

    def test_time(self):
        waves = synthetic()
        panel,proofs = replay(waves)
        counts = [p.bill["count"] for p in proofs]
        self.assertEqual(counts[0],0)
        self.assertGreater(counts[1],0)
        self.assertTrue(all(p==np.full(len(p)//8,.5,"<f8").tobytes()
                            for proof in proofs[:2] for p in proof.prediction))
        modified = list(waves)
        modified[1] = [(x,1-y,ids) for x,y,ids in waves[1]]
        _,other = replay(modified)
        self.assertEqual(other[1].prediction,proofs[1].prediction)
        self.assertNotEqual(other[2].prediction,proofs[2].prediction)
        self.assertEqual(panel["all"]["tasks"],32)
        self.assertEqual(panel["later"]["tasks"],24)
        with self.assertRaises(ValueError):
            replay([waves[0]]*4)


def smoke():
    from ..direct_native.build import compile_c
    from ..direct_word.word import assemble
    from .client import Cluster
    from .run import measure
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        _,_,h,_ = assemble(folder/"inline.so",True)
        c,_ = compile_c(folder/"c.so")
        records = [(name,str(folder/(name+".so")),v["image"]) for name,v in (("inline",h),("c",c))]
        waves = synthetic()
        _,expected = replay(waves)
        with Cluster(records) as cluster:
            record,_ = measure(cluster,waves,expected,1)
            check(cluster.version==48,"smoke")
        print([v["bill"] for v in record["waves"]],cluster.cost)


if __name__=="__main__":
    smoke()
