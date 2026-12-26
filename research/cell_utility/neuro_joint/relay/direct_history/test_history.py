from unittest import TestCase

import numpy as np

from ..direct_stream.protocol import SCHEDULE
from ..direct_stream.test_stream import synthetic
from .system import COLUMNS,evaluate,prices,reserve
from .wire import DIMS,PRECISIONS,decode,encode,pack,publish,size,stats,unpack


class History(TestCase):
    def test_frames(self):
        rng = np.random.default_rng(654789)
        for d in DIMS:
            for n in (1,19,512):
                a = rng.integers(0,2,(n,d))
                a[:,0] = 1
                y = rng.integers(0,2,n)
                state = stats(a,y)
                blob,plain = encode(state,n,1,3)
                self.assertLessEqual(len(blob),plain)
                self.assertTrue(np.array_equal(state,decode(blob,1,3,d)))
                for data,seq in ((blob,4),(blob[:-1],3),(blob+bytes([0]),3)):
                    with self.assertRaises(ValueError):
                        decode(data,1,seq,d)

    def test_format(self):
        rng = np.random.default_rng(487123)
        for d in DIMS:
            for bits in PRECISIONS:
                for scale in (0.,1.e-70,1.e-30,.5,1.,1000.):
                    values = rng.normal(0.,scale,d)
                    raw = pack(values,bits)
                    restored = unpack(raw,d,bits)
                    self.assertEqual(size(d,bits),len(raw))
                    self.assertEqual(pack(restored,bits),raw)
                    with self.assertRaises(ValueError):
                        unpack(raw[:-1],d,bits)
                if bits<32:
                    raw = pack(np.zeros(d),bits)
                    for z in (raw[:2]+bytes([1<<(bits-1)])+raw[3:],raw[:-1]+bytes([128])):
                        with self.assertRaises(ValueError):
                            unpack(z,d,bits)
                outputs,_ = publish([values]*8,bits,2)
                self.assertTrue(all(m.tobytes()==outputs[0].tobytes() for m in outputs))

    def test_defer(self):
        d,up = 65,3000
        barrier = prices(d,up,32)+SCHEDULE
        take,spent,balance,cap = reserve(0,0,barrier-1,d,up,8,32)
        self.assertFalse(take)
        self.assertEqual(spent,SCHEDULE)
        take,spent,balance,cap = reserve(balance,cap,SCHEDULE+1,d,up,8,32)
        self.assertTrue(take)
        self.assertGreater(balance,cap)
        self.assertEqual(cap,0)
        with self.assertRaises(ValueError):
            reserve(0,0,SCHEDULE-1,d,up,8,8)

    def test_synthetic(self):
        waves = synthetic()
        small = [8,8,8,8]
        empty,_ = evaluate(waves,small,COLUMNS["first16"],False,8,8)
        self.assertTrue(all(v[-1]==0 for v in empty["ledger"]))
        self.assertEqual(empty["all"]["shared"]["brier"],.25)
        large = [8,50000,8,50000]
        for key in ("first16","random32","first64"):
            outcomes = []
            for leave in (False,True):
                for bits,limit in ((8,32),(32,32),(64,64)):
                    result,_ = evaluate(waves,large,COLUMNS[key],leave,bits,limit)
                    if limit==32:
                        self.assertEqual([v[-1] for v in result["ledger"]],[0,1,1,1])
                        outcomes.append([v[4:] for v in result["ledger"]])
                    else:
                        self.assertEqual(result["audit"]["quantization"],0)
                    self.assertLess(result["audit"]["equation"],1.e-9)
            self.assertTrue(all(v==outcomes[0] for v in outcomes))
