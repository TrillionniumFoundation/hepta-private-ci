from unittest import TestCase

import numpy as np

from ..direct_history.system import COLUMNS,evaluate as older
from ..direct_history.wire import encode as packet,stats
from ..direct_stream.test_stream import synthetic
from .run import MODES,evaluate
from .wire import attach,encode,reserve,restore,separate,width


class Lexical(TestCase):
    def test_word(self):
        rng = np.random.default_rng(3946)
        for bits in (4,8):
            for scale in (0.,1.e-70,.01,10000.):
                value = rng.normal(0.,scale,256)
                raw = encode(value,bits)
                self.assertEqual(len(raw),width(bits))
                self.assertEqual(encode(restore(raw,bits),bits),raw)
                for blob in (raw[:-1],raw+bytes([0]),raw[:16]+bytes([1<<(bits-1)])+raw[17:]):
                    with self.assertRaises(ValueError):
                        restore(blob,bits)

    def test_combined(self):
        rng = np.random.default_rng(590)
        a = rng.integers(0,2,(64,17))
        a[:,0] = 1
        state = stats(a,rng.integers(0,2,64))
        blob,_ = packet(state,64,2,3)
        value = encode(rng.normal(0.,1.,256),4)
        raw = attach(blob,value,2,3,4)
        counts,data = separate(raw,2,3,17,4)
        self.assertTrue(np.array_equal(counts,state))
        self.assertTrue(np.array_equal(data,restore(value,4)))
        for node,seq,bits in ((2,4,4),(3,3,4),(2,3,8)):
            with self.assertRaises(ValueError):
                separate(raw,node,seq,17,bits)

    def test_limit(self):
        cost = reserve(0,0,8,17,1304,4,4)[1]
        tight = reserve(0,0,cost,17,1304,4,4)
        self.assertEqual(tight[2:], [cost,0,0,1])
        self.assertEqual(reserve(0,0,cost-1,17,1304,4,4)[-1],0)
        self.assertEqual(reserve(0,0,cost,17,1304,4,8)[-1],0)

    def test_equal_bytes(self):
        waves = synthetic()
        cols = COLUMNS["first16"]
        credits = [20000]*4
        original,_ = older(waves,credits,cols,False,8,8)
        values = []
        for mode in MODES:
            result,_ = evaluate(waves,"retail_o4_forward",credits,cols,4,4,mode)
            values.append(result["ledger"])
            self.assertLess(result["audit"]["identity"][1],1.e-8)
            if mode=="zeros":
                for subset in ("all","later"):
                    self.assertEqual(result[subset],original[subset])
        self.assertTrue(all(v==values[0] for v in values))
