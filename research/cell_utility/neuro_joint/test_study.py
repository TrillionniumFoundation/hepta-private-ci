import json
import unittest
import numpy as np

from temporal import reference
from .study import HERE,NAMES,moments,merge,paired,simple


class JointAblation(unittest.TestCase):
    def test_smoothing(self):
        x = np.random.default_rng(56).integers(0,2,size=(70,64))
        packet = dict(episodes=[dict(features=x[:30]),dict(features=x[30:])])
        np.testing.assert_array_equal(simple(packet),reference(packet,True)[0]>0)

    def test_permutation(self):
        u = np.zeros((65,67),dtype=np.int64)
        u[64,64:] = [1,1,0]
        shards = {k:{n:i*u for n in NAMES} for i,k in enumerate(('a','b','c','d'))}
        result,_ = merge(shards)
        self.assertTrue(np.array_equal(result["lag-d"],3*u))
        self.assertEqual(len(result),25)

    def test_pairing(self):
        keys = np.repeat(np.arange(9),6)
        labels = np.arange(len(keys))%2
        right = {n:labels==1 for n in NAMES}
        read = paired(keys,labels,right)
        self.assertFalse(read["pass_pooled"])
        self.assertEqual(read["variants"]["lag"]["balanced"]["rate"],.5)
        self.assertEqual(read["variants"]["raw"]["hit"]["interval"],[0,0])

    def test_log(self):
        log = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(len(log["train"]),25)
        self.assertEqual(sum(p["n"] for p in log["shards"].values()),7725)
        for p in log["panels"].values():
            self.assertEqual(p["audit"]["changed_from_ema"],0)
            self.assertEqual(p["score"]["trace"],p["score"]["ema"])
        self.assertFalse(log["passes"])
