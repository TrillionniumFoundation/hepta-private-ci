from unittest import TestCase
import json
from .run import HERE,lock
from ..direct_cancel_online.replay import ORDERS,RATES
from .memory import TOPOLOGY


class Test(TestCase):
    def test_all(self):
        records = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(records["source"],lock())
        forecasts = json.loads((HERE/"selection.json").read_bytes())
        self.assertEqual({k:records[k] for k in forecasts},forecasts)
        graphs = json.loads((HERE.parent/"direct_cancel_graph/results.json").read_bytes())
        baseline = graphs["evaluation"]["panels"]
        bills = records["choice"]["bills"]
        panels = records["evaluation"]["panels"]
        self.assertEqual(len(panels),24)
        for o in ORDERS:
            for r in RATES:
                for group,labels in (("all",["full"]),("unseen",["0","1"]),("side0",["0"]),("side1",["1"])):
                    row = panels[o+"/"+r+"/"+group]
                    ref = baseline[group.replace("side","unseen")]
                    cost = [bills[o+"/"+r+"/"+k] for k in labels]
                    self.assertEqual(row["tasks"],ref["tasks"])
                    self.assertEqual(row["tasks"],sum(b["rows"] for b in cost))
                    self.assertEqual(row["matched"],sum(b["extra_overlap"] for b in cost))
                    self.assertEqual(row["fresh"],sum(b.get("fresh",0) for b in cost))
                    self.assertEqual(row["status"]-row["fresh"],sum(b.get("suppressed",0) for b in cost))
                    for t in TOPOLOGY:
                        m = row["metrics"]
                        self.assertEqual(m[t+"/0/none"]["loss"],ref["metrics"][t]["loss"])
                        effects = row["effects"][t]
                        for where,d in effects.items():
                            self.assertLessEqual(abs(d["gain"]-d["interaction"]-d["keys"]-d["counts"]),2)
                        self.assertEqual(effects["miss"]["keys"],0)
                        self.assertEqual(effects["miss"]["interaction"],0)
                        self.assertEqual(effects["all"]["gain"],m[t+"/1/live"]["gain"])
                        if r=="never":
                            self.assertEqual(effects["all"]["gain"],0)
                        if group!="all":
                            self.assertEqual(m[t+"/0/none"]["loss"],m[t+"/0/train"]["loss"])
