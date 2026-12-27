import json
from collections import Counter
from math import ceil
from unittest import TestCase
from .run import HERE,lock


class Tests(TestCase):
    def test_replay(self):
        data = json.loads((HERE/"results.json").read_bytes())
        ev = data.pop("evaluation")
        self.assertEqual(data,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(data["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_dual/results.json").read_bytes())
        self.assertEqual(data["choice"]["prior"],old["choice"]["commitment"])
        self.assertEqual(ev["audit"],old["evaluation"]["audit"])
        counts = Counter()
        for name,panels in ev["panels"].items():
            sizes = [688] if name=="all" else [206,119]
            for key,modes in panels.items():
                window,price = key.split("/",1)
                batches = sum(ceil(n/(int(window) or n)) for n in sizes)
                oldp = old["evaluation"]["panels"][name]["prices"][price]
                local,ref = modes["local"],modes["independent"]
                self.assertLessEqual(ref["expected_calls"],local["expected_calls"])
                self.assertLessEqual(ref["calls"],local["calls"])
                for field in ("sample","hits","losses"):
                    self.assertEqual(local[field],oldp[field])
                    self.assertEqual(ref[field],local[field])
                self.assertEqual(local["variance"],ref["variance"])
                for mode,row in modes.items():
                    counts[mode] += row["calls"]
                    self.assertEqual(oldp["buy"],row["buyers"])
                    self.assertEqual(oldp["tasks"],row["tasks"])
                    self.assertEqual(oldp["expected"],row["expected"])
                    self.assertEqual(row["loss_mass"],ref["loss_mass"])
                    self.assertGreaterEqual(row["variance"],0)
                    self.assertGreaterEqual(row["loss_pairs"],0)
                    self.assertEqual(row["lower"],ref["lower"])
                    self.assertLessEqual(row["lower"],row["expected_calls"])
                    if mode!="local":
                        self.assertLessEqual(row["expected_calls"],ref["expected_calls"])
                    self.assertLessEqual(row["calls"],row["buyers"])
                    self.assertEqual(row["bytes"],sum(row.get(k,0) for k in ("seed","upload","reply","ack")))
                    net = int(mode!="local")*7*batches
                    self.assertEqual(row["packets"],net*(3+int(mode=="rank")))
                    self.assertEqual(row.get("ack",0),4*net)
                    self.assertEqual(row.get("seed",0),12*net*int(mode=="rank"))
                    if window=="1":
                        self.assertEqual(row["expected_calls"],row["buyers"]*10**12)
                        self.assertEqual(row["variance"],ref["variance"])
                        self.assertEqual(row["loss_covariance"],0)
        self.assertEqual(dict(counts),data["choice"]["status"])
