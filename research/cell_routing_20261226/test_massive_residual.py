"""Cross-device offer binding, ablation identity, graph budgets and request assignment."""
from base64 import b64decode
import json
from pathlib import Path
import unittest
import numpy as np

from massive_residual import (ROOT,body,derive,panels12,rebuild,records,verify)
from massive_residual_peer import PACK,META,encode,proposal


class Residual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc,cls.args = rebuild()
        cls.offers = json.loads((ROOT/"massive_residual_offers.json").read_bytes())
        cls.names = json.loads((ROOT/"residual_terms.json").read_bytes())

    def test_local_solve(self):
        task,demo,states,_,_ = self.args
        from massive_graph import e5
        codes = e5()
        for rank in range(4):
            idx,y = demo.admit(1<<rank,7)
            rows = [[int(i),int(demo.supporters[i]),codes[i].tolist(),int(a)]
                    for i,a in zip(idx,y,strict=True)]
            output,info = proposal(rows,self.names)
            frame = b64decode(self.offers[rank]["data"])
            self.assertEqual(verify(frame,rank,self.doc["ref"]),output)
            self.assertEqual(output,states[rank][3].tolist())
            self.assertEqual(info["clip"],0)
            self.assertGreater(info["round_gap"],1e-8)
            self.assertEqual(len(frame),3972)

    def test_binding(self):
        ref = self.doc["ref"]
        frame = b64decode(self.offers[0]["data"])
        for f,r,h in [(frame[:-1],0,ref),(frame,1,ref),(frame,0,"0"*64),
                      (frame[:65]+bytes([frame[65]^1])+frame[66:],0,ref)]:
            with self.assertRaises(ValueError):
                verify(f,r,h)
        vals = list(PACK.unpack_from(frame,META.size))
        vals[0] = -128
        with self.assertRaises(ValueError):
            encode(0,ref,sum(vals[-60:]),vals)
        receipts = json.loads((ROOT/"massive_residual_checks.json").read_bytes())
        receipts[1]["states"]["2"] = "0"*64
        with self.assertRaises(ValueError):
            records(self.args[2],receipts)

    def test_interactions(self):
        for k,r in self.doc["norms"].items():
            self.assertLess(r["error"],1e-10)
            self.assertLessEqual(r["nonadd"],r["cross"]+1e-11)
            self.assertLessEqual(r["quantization"],np.sqrt(3840)*int(k).bit_count()/2048)
            if int(k).bit_count()==1:
                self.assertLess(r["nonadd"],1e-12)
        graphs = self.doc["graphs"]
        self.assertEqual(len({tuple(g[0]) for g in graphs}),9)
        self.assertEqual(self.doc["selected"],min(graphs,key=lambda r:(-r[1],-r[2],r[0]))[0])

    def test_published(self):
        result = panels12()
        self.assertEqual(body(result)+b"\n",(ROOT/"massive_residual.json").read_bytes())
        for k in ("v","t"):
            totals = result[k]["totals"]
            a,b = totals["wire_gate_choice"]
            self.assertEqual(result[k]["passed"],all(a>=totals[c][0] and b>totals[c][1]
                                for c in ("wire_gate_single","wire_gate_fixed")))


if __name__=="__main__":
    unittest.main()
