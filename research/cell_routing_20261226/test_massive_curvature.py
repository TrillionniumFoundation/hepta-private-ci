"""Check singletons, exact factors, numerical bounds, packet scope and graph reuse."""
from pathlib import Path
import json
import unittest
import numpy as np

from massive_curvature import study
from massive_curvature_fit import RIDGE,EYE,compact,corrected,decode,encode,restore
from massive_residual import ROOT,body,rebuild


class Curvature(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,(_,_,cls.states,_,_) = rebuild()
        cls.packets = json.loads((ROOT/"massive_residual_offers.json").read_bytes())

    def test_exact(self):
        for bits in range(1,16):
            group = [s for i,s in enumerate(self.states) if bits&(1<<i)]
            gram = [s[0] for s in group]
            vectors = []
            for g in gram:
                ev,c = np.linalg.eigh(g)
                vectors.append(np.sqrt(np.maximum(ev,0))[:,None]*c.T)
            value = np.linalg.solve(RIDGE*EYE+sum(gram),sum(s[1] for s in group))
            local = [s[2] for s in group]
            for op in (restore,compact):
                result = op(vectors,local)
                self.assertLess(np.max(abs(result-value)),1e-11)
            no_data = [np.zeros((0,64)) for s in group]
            self.assertLess(np.max(abs(restore(no_data,local)-sum(local))),1e-11)

    def test_roundtrip(self):
        for j,packet in enumerate(self.packets):
            for rank in (1,2,8,64):
                raw = encode(self.states[j][0],packet,rank)
                self.assertEqual(len(raw),104+rank*128)
                v = decode(raw,packet,rank)
                self.assertEqual(v.shape,(rank,64))
                with self.assertRaises(ValueError):
                    decode(raw[:-1],packet,rank)
                with self.assertRaises(ValueError):
                    decode(raw,self.packets[(j+1)%4],rank)
                with self.assertRaises(ValueError):
                    decode(raw,packet,4)
                with self.assertRaises(ValueError):
                    decode(raw,{**packet,"stamp":"0"*64},rank)

    def test_dual(self):
        rng = np.random.default_rng(10103)
        for m in (1,2,4):
            v = [rng.normal(size=(8,64)) for _ in range(m)]
            local = [rng.normal(size=(64,60)) for _ in range(m)]
            w = restore(v,local)
            self.assertLess(np.max(abs(w-compact(v,local))),1e-10)
            g = sum((RIDGE*EYE+u.T@u)@a for u,a in zip(v,local,strict=True))
            self.assertLess(np.max(abs((RIDGE*EYE+sum(u.T@u for u in v))@w-g)),1e-9)

    def test_decisions(self):
        result = study()
        self.assertEqual(body(result)+b"\n",(ROOT/"massive_curvature.json").read_bytes())
        old = json.loads((ROOT/"massive_residual.json").read_bytes())
        for p in ("v","t"):
            for s,name in [("full","full"),("sparse","choice")]:
                for tag,mode in [("quantized","wire"),("unrounded","local"),("exact","exact")]:
                    score = result["scores"]["0"][p][s][tag][:2]
                    self.assertEqual(score,old[p]["totals"][mode+"_gate_"+name])
        self.assertTrue(result["weight"])
        self.assertTrue(all(a[0]<=a[1]+1e-11 and a[1]<=a[2]+1e-11
                            for row in result["bounds"].values() for a in row.values()))


if __name__=="__main__":
    unittest.main()
