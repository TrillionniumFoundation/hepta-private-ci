from collections import Counter
from unittest import TestCase
import json
from .run import HERE,lock


class Test(TestCase):
    def test_replay(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_match/results.json").read_bytes())
        for k in ("assigned","prior","prior_calls","details"):
            self.assertEqual(old["choice"][k],obj["choice"][k])
        self.assertEqual(old["evaluation"]["audit"],ev["audit"])
        counts = Counter()
        for name,panels in ev["panels"].items():
            for key,modes in panels.items():
                prev = old["evaluation"]["panels"][name][key]
                local,root = modes["local"],modes["global"]
                self.assertEqual(root["simple"],prev["pair"]["lower"])
                self.assertLessEqual(root["lower"],local["expected_calls"])
                self.assertLessEqual(root["saved"],root["possible"])
                for f in ("packets","upload","reply","ack","bytes"):
                    self.assertEqual(root[f],prev["pair"][f])
                for mode,row in modes.items():
                    counts[mode] += row["calls"]
                    ref = prev["local"]
                    for field in ("expected","buyers","tasks","loss_mass"):
                        self.assertEqual(row[field],ref[field])
                    self.assertLessEqual(row["simple"],row["lower"])
                    self.assertLessEqual(row["lower"],row["expected_calls"])
                    self.assertLessEqual(row["expected_calls"],row["buyers"]*10**12)
                    self.assertLessEqual(row["calls"],row["buyers"])
                    self.assertGreaterEqual(row["variance"],0)
                    self.assertGreaterEqual(row["loss_pairs"],0)
                    self.assertEqual(row.get("components",0),
                                     sum(row.get(a,0) for a in ("layered","lp","unresolved")))
                    if row.get("unresolved",0)==0:
                        self.assertEqual(row["lower"],row["expected_calls"])
                    if key.startswith("1/"):
                        self.assertEqual(row["variance"],ref["variance"])
                        self.assertEqual(row["loss_pairs"],ref["loss_pairs"])
                for mode,ref in prev.items():
                    node = local if mode=="local" else root
                    self.assertLessEqual(node["lower"],ref["expected_calls"])
        self.assertEqual(dict(counts),obj["choice"]["status"])
