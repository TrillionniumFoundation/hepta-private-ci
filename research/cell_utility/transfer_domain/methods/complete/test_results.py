import json
import unittest
from prefix import root
from .model import HERE
from .score import MAIN


class FullResults(unittest.TestCase):
    def test_stages(self):
        r = json.loads((HERE/"results.json").read_bytes())
        for name,source in [("method","selection/preserve.json"),("value","arguments/readout.json")]:
            self.assertEqual(r[name],root(json.loads((HERE.parent/source).read_bytes())))
        fields = r["breakdown"]
        self.assertEqual(sum(v["fields"] for v in fields.values()),22610)
        self.assertEqual(sum(v["primary_correct"] for v in fields.values()),13766)
        self.assertEqual(len(r["stats"]),16)
        for k,t in r["stats"].items():
            route,_,values = k.split("_")
            stages = r["stages"][route]
            self.assertEqual(t["reply"]+t["extra"],16697)
            self.assertEqual(t["complete_proposals"]+t["incomplete"],6652)
            self.assertEqual(t["miss"]+t["wrong_method"]+stages["method"],7666)
            self.assertEqual(t["wrong_keys"]+t["missing_value"]+t["wrong_value"]+t["full"],
                             stages["method"])
            self.assertLessEqual(t["full"],stages[values+"_oracle_keys"])
            self.assertLessEqual(t["nonempty"],t["full"])
            self.assertAlmostEqual(t["precision"],t["full"]/t["complete_proposals"])
            self.assertAlmostEqual(t["nonempty_recall"],t["nonempty"]/7462)
        self.assertTrue(all(t["interval"][0]>0 for t in r["tests"].values()))
        self.assertTrue(r["comparison"])
        self.assertGreater(r["stats"][MAIN]["nonempty_recall"],.1)
        self.assertLess(r["stats"][MAIN]["precision"],.8)
        self.assertFalse(r["passed"])
