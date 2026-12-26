import unittest
from copy import deepcopy
import json
import os
from pathlib import Path
import call_worker as w
import call_wire as cw
from call_frames import jobs,start


class CallWire(unittest.TestCase):
    def test_words(self):
        for bits in [1,3,9]:
            a = list(range(1<<bits))
            self.assertEqual(w.unpack(w.pack(a,bits),bits,len(a)),a)
        for x in ([8],[-1],[True]):
            with self.assertRaises(ValueError):
                w.pack(x,3)
        with self.assertRaises(ValueError):
            w.unpack(bytes([8]),3,1)

    def test_omission(self):
        v = {(0,0,j):[j]*5 for j in range(1,10)}
        self.assertEqual(w.choose(0,0,-1,v,1),[9]*5)
        self.assertEqual(w.choose(0,0,1,v,1),[8]*5)
        v[0,0,9] = [1000]*5
        self.assertEqual(w.choose(0,0,1,v,1),[8]*5)

    def test_sums(self):
        rep = json.loads(Path(__file__).with_name("call_wire.json").read_bytes())
        v = rep["verified"]
        cases = [r for group in v["settings"].values() for r in group.values()]
        self.assertEqual(len(cases),10)
        self.assertEqual(sum(t["selected"][1] for t in cases),v["applications"])
        self.assertEqual(sum(t["remaining"] for t in cases),v["policies"])
        self.assertEqual(v["deliveries"],rep["costs"]["route"]["records"])
        self.assertEqual(v["deliveries"],rep["costs"]["deliver"]["records"])

    def test_wrong_endpoint(self):
        data = [[d,i,w.enc(w.pack([1]*w.N[d],9))] for d in (0,1) for i in w.own(0)]
        data[1][1]=1
        with self.assertRaises(ValueError):
            w.compute(dict(rows=data,step=0,role=0,code=w.CODE,inbox={},epoch="00"*32))

    @unittest.skipUnless(os.getenv("MATRIX"),"public snapshot")
    def test_mail(self):
        items,epoch = start(os.environ["MATRIX"])
        last = []
        for step in range(4):
            j = jobs(items,epoch,step,last)
            last = [w.compute(v) for v in j]
            if step>0:
                x = deepcopy(j[0])
                x["inbox"]["0"] = j[1]["inbox"]["0"]
                with self.assertRaises(ValueError):
                    w.compute(x)
                x = deepcopy(j[0])
                x["epoch"]="00"*32
                with self.assertRaises(ValueError):
                    w.compute(x)
                x = deepcopy(j[0])
                x["inbox"].pop("3")
                with self.assertRaises(ValueError):
                    w.compute(x)

    @unittest.skipUnless(os.getenv("MAIL") and os.getenv("MATRIX"),"four-host receipts")
    def test_workers(self):
        actual = cw.main(os.environ["MATRIX"],os.environ["MAIL"])
        self.assertEqual(actual,json.loads(Path(__file__).with_name("call_wire.json").read_bytes()))
