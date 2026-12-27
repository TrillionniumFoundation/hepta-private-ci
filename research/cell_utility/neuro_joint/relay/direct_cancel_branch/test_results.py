from unittest import TestCase
from .run import HERE,lock
from .trees import catalogue
import json


class Test(TestCase):
    def test_fit(self):
        r = json.loads((HERE/"fit.json").read_bytes())
        self.assertEqual(r["source"],lock())
        codes = catalogue()
        for tag,row in r["learned"].items():
            for name,idx in row["indices"].items():
                self.assertEqual(row["trees"][name],list(codes[idx][0][-1]))
            prices = {m:sum(v.values()) for m,v in row["costs"].items()}
            slots = max(row["counts"])//8
            self.assertEqual(prices,dict(shape=0,volume=196,static=3934,dynamic=2198+slots*5152))
            for name in ("dynamic","static"):
                diag = row["diagnostics"][name]
                self.assertLessEqual(diag["error"],round(4*1e12/2**19))
                self.assertTrue(0<=diag["optimum"]-diag["achieved"]<=1+8*1e12/2**19)
            self.assertEqual(row["diagnostics"]["dynamic"]["prefix"]["orders"],2*sum(row["counts"]))

    def test_pairs(self):
        r = json.loads((HERE/"results.json").read_bytes())
        p = json.loads((HERE/"selection.json").read_bytes())
        self.assertEqual(r["learned"],json.loads((HERE/"fit.json").read_bytes())["learned"])
        self.assertEqual(p,{k:v for k,v in r.items() if k!="evaluation"})
        parent = json.loads((HERE.parent/"direct_cancel_cuts/results.json").read_bytes())
        self.assertEqual(r["choice"],parent["choice"])
        for tag,row in r["evaluation"]["panels"].items():
            prev = parent["evaluation"]["panels"][tag]
            joint = tag.endswith("unseen")
            best = prev["frontier"]["3/2"]["best"]["worst"]
            if joint:
                self.assertGreaterEqual(row["bounds"]["oracle"],best)
            else:
                self.assertEqual(row["bounds"]["oracle"],best)
            self.assertEqual(row["bounds"]["joint"],1890**(1+int(joint)))
            self.assertEqual(row["timely"],prev["timely"])
            self.assertLessEqual(row["bounds"]["expected_worst"],row["bounds"]["fixed"]["worst"])
            for control in ("tree","star","shape"):
                m = prev["frontier"]["3/2"]["live"] if control=="shape" else prev[control]
                self.assertEqual(m["gains"],row["arms"][control]["absolute"]["gains"])
            for policy,arm in row["arms"].items():
                for label,deltas in arm["contrast"].items():
                    self.assertLessEqual(deltas["worst"],deltas["difference_of_minima"])
                    for a,b,d in zip(arm["absolute"]["gains"],row["arms"][label]["absolute"]["gains"],
                                     deltas["gains"],strict=True):
                        self.assertLessEqual(abs(a-b-d),1)