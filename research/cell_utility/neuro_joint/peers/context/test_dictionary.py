from copy import deepcopy
from pathlib import Path
import json
import unittest

import numpy as np

from .dictionary import Selector,envelopes,read,simulate,wire


class CompressedTests(unittest.TestCase):
    def test_encoding(self):
        a = np.linspace(0,1,64)
        a[4] = -1
        v = wire(a)
        self.assertEqual((len(v),v[0],v[-1],v[4]),(64,1,255,0))
        np.testing.assert_allclose(read(v),a,atol=1/508)
        for bad in (np.ones(63),np.full(64,np.nan),np.full(64,-.01)):
            with self.assertRaises(ValueError):
                wire(bad)
        for bad in (v[:-1],v+b"!",bytearray(v)):
            with self.assertRaises(ValueError):
                read(bad)

    def test_suppression_and_slot(self):
        zero,one = bytes(64),bytes([1])*64
        book = {zero:0,one:1}
        pop = [Selector(i,3,book) for i in range(3)]
        for i,n in enumerate((3,4,5)):
            client = pop[i].local
            client.counts[1][zero] = n
            client.sums[1][zero] = n
            client.coarse[0] = (n,n)
        msg = envelopes([p.local for p in pop],book)
        self.assertEqual(msg[0,0,0],-1)
        self.assertGreater(msg[2,0,0],0)
        self.assertEqual(msg[1,1,0],(4+4*.75)/8)
        self.assertEqual(msg[3,1,17],msg[0,1,0])
        pred,k,x,status = pop[0].predict([(0,None,zero),(7,None,one),
                                         (0,None,bytes([1])+bytes(63))],msg)
        self.assertEqual(k.tolist(),[0,1,64])
        self.assertEqual(status[:,2].tolist(),[2,0,0])
        self.assertAlmostEqual(pred[0,0],x[0,0].mean())
        np.testing.assert_allclose(pred[1],.5)
        np.testing.assert_allclose(pred[2],5/7)

    def test_delayed_predictions(self):
        tasks = [[([(0,None,bytes(64))]*3,np.ones(3)) for _ in range(3)] for _ in range(11)]
        other = deepcopy(tasks)
        other[6][1][1][0] = 0
        v,w = [simulate(t,{bytes(64):0},True)[-1] for t in (tasks,other)]
        np.testing.assert_array_equal(v[:7],w[:7])
        self.assertFalse(np.array_equal(v[7][1],w[7][1]))
        np.testing.assert_array_equal(v[7][0],w[7][0])
        self.assertNotEqual(v[8][0][0,0],w[8][0][0,0])
        self.assertEqual(v[8][0][0,-1],w[8][0][0,-1])

    def test_record(self):
        r = json.loads(Path(__file__).with_name("dictionary_results.json").read_bytes())
        self.assertEqual(r["cost"]["relay_bytes"],14*64*12*11)
        self.assertFalse(r["passes"])
        a = [s["suffix"] for s in r["conditions"].values()]
        self.assertEqual(sum(s["rows"] for s in a),11536)
        self.assertEqual(sum(s["counters"]["any_peer"] for s in a),3450)
        self.assertEqual(sum(s["counters"]["decisions"] for s in a),19)
        for s in a:
            lo,hi = s["primary_minus"]["uniform"]["interval"]
            self.assertLess(lo,0)
            self.assertGreater(hi,0)
