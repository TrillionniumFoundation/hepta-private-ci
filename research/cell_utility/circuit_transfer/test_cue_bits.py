import json
import unittest
import numpy as np

import cue as c
import cue_bits as b
import cue_worker as w
import cue_relay as r


class Bits(unittest.TestCase):
    def test_onset(self):
        own = np.zeros((1,16,128),dtype=np.int64)
        peer = own.copy()
        peer[0,0,:2] = [3,3]
        own[0,0,0] = c.CONFIRM
        self.assertEqual(b.monitor(own,peer)[0,0],2)
        self.assertEqual(b.monitor(own,peer,1)[0,0],3)
        self.assertEqual(w.decide(own[0,0].tolist(),[3]*3),2)
        self.assertEqual(w.decide([0]*128,[2**128-1]*3),129)

    def test_order(self):
        self.assertEqual(w.choose(0,[0]*16),[1,2,3])
        with self.assertRaises(ValueError):
            w.choose(0,[1<<48]*16)
        with self.assertRaises(ValueError):
            w.unpack(r.pack([np.full((5,2),2)]),1,4,5)
        with self.assertRaises(ValueError):
            w.unpack(r.pack([np.full((4,2),256)]),1,4,5)
        with self.assertRaises(ValueError):
            w.decide([0]*128,[0]*2)

    def test_graph(self):
        y = json.loads((r.HERE/"cue_bits.json").read_bytes())
        expected = b.report(y["tests"])
        self.assertEqual(expected,{k:y[k] for k in expected})
        self.assertTrue(y["passed"])
        self.assertEqual(b.fold(0),y["tests"][0])
        for z in range(8):
            _,_,pairs = b.training(z)
            for name,(n,x) in zip(("weak","strong"),pairs):
                sketch = [w.sketch(list(zip(n[:,i].tolist(),x[:,i].tolist()))) for i in range(16)]
                self.assertEqual([w.choose(i,sketch) for i in range(16)],y["tests"][z]["graphs"][name])

    def test_device_outputs(self):
        known = json.loads((r.HERE/"cue_receipts.json").read_bytes())
        def local(tasks):
            results = []
            for p in tasks:
                record = known["phases"][p["mode"]+str(p["role"])]
                output = w.work(p)
                self.assertEqual(record["request"],w.identity(p))
                self.assertEqual(record["result"],w.identity(output))
                self.assertEqual(len(r.script(p)),record["stdin"])
                results.append(output)
            return results
        a,train,score = r.prepare()
        second,hints = r.route(local(a),train,score)
        third,links = r.assignment(local(second),train,a,hints)
        self.assertEqual(r.review(local(third),score,links),known["verified"])
