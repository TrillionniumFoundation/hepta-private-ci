import json
from unittest import TestCase
from .run import HERE,lock
from .replay import TOPOLOGY


class Test(TestCase):
    def test_all(self):
        rec = json.loads((HERE/"results.json").read_bytes())
        prior = json.loads((HERE.parent/"direct_cancel_memory/results.json").read_bytes())
        self.assertEqual(rec["source"],lock())
        prepared = json.loads((HERE/"selection.json").read_bytes())
        self.assertEqual({k:rec[k] for k in prepared},prepared)
        kernels = rec["choice"]["kernels"]
        calls = sum(r["fresh"] for r in rec["choice"]["bills"].values())
        self.assertEqual(kernels["single"],2*calls)
        self.assertEqual(kernels["single_events"],kernels["batch_events"])
        for kind in ("batch","single"):
            self.assertEqual(kernels[kind+"_bytes"],kernels[kind]*40+2*calls)
        panels = rec["evaluation"]["panels"]
        self.assertEqual(len(panels),16)
        for tag,row in panels.items():
            old = prior["evaluation"]["panels"][tag]
            self.assertEqual(row["calls"],old["fresh"])
            self.assertEqual(row["tasks"],old["tasks"])
            self.assertEqual(row["accounts"],old["accounts"])
            for t in TOPOLOGY:
                a = row["metrics"][t+"/count"]
                self.assertEqual(a,row["metrics"][t+"/variable"])
                b = old["metrics"][t+"/1/live"]
                for k in ("loss","hits","false","gain","cells","best","worst"):
                    self.assertEqual(a[k],b[k])
                self.assertEqual(a["cap"],b["cap_fresh"])
                self.assertEqual(a["users"],b["macro"])
