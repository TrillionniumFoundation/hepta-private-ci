from collections import Counter
from unittest import TestCase
import json
from .run import HERE,lock
from .law import ORDERS,examples


class Test(TestCase):
    def test_replay(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        self.assertEqual(obj["choice"]["theory"],examples())
        old = json.loads((HERE.parent/"direct_cancel_match/results.json").read_bytes())
        opt = json.loads((HERE.parent/"direct_cancel_joint/results.json").read_bytes())
        for k in ("assigned","prior","prior_calls","details"):
            self.assertEqual(old["choice"][k],obj["choice"][k])
        self.assertEqual(old["evaluation"]["audit"],ev["audit"])
        counts = Counter()
        for name,panels in ev["panels"].items():
            for key,modes in panels.items():
                ref = old["evaluation"]["panels"][name][key]["independent"]
                best = opt["evaluation"]["panels"][name][key]
                for rule in ORDERS:
                    local,root = modes["local/"+rule],modes["global/"+rule]
                    self.assertEqual(root["ack"],ref["ack"])
                    self.assertEqual(root["seed"]*4,root["ack"]*5)
                    self.assertLessEqual(root["expected_calls"],local["expected_calls"])
                    self.assertEqual(local["bytes"],0)
                for mode,row in modes.items():
                    place = mode.split("/")[0]
                    counts[mode] += row["calls"]
                    for field in ("expected","buyers","tasks","loss_mass"):
                        self.assertEqual(row[field],ref[field])
                    self.assertLessEqual(best[place]["lower"],row["expected_calls"])
                    self.assertLessEqual(row["expected_calls"],row["buyers"]*10**12)
                    self.assertLessEqual(row["calls"],row["buyers"])
                    self.assertGreaterEqual(row["variance"],0)
                    self.assertGreaterEqual(row["loss_pairs"],0)
                    self.assertLessEqual(row["minimum"],(row["sample"]+1)*row["tasks"])
                    self.assertLessEqual(row["minimum"],(row["expected"]+1)*row["tasks"])
                    self.assertEqual(row["bytes"],sum(row[f] for f in ("upload","reply","ack","seed")))
                    if key.startswith("1/"):
                        self.assertEqual(row["variance"],ref["variance"])
                        self.assertEqual(row["loss_pairs"],ref["loss_pairs"])
        self.assertEqual(dict(counts),obj["choice"]["status"])
