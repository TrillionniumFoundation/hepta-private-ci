import json
import unittest
from .fit import HERE


class Teachers(unittest.TestCase):
    def test_split_and_labels(self):
        source = json.loads((HERE/"profile.json").read_bytes())
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(sum(t["used"] for m in source.values() for t in m["teachers"]),631)
        self.assertEqual(sum(t["replies"] for m in source.values() for t in m["teachers"]),4176)
        self.assertEqual(len(data["panels"]),6)
        self.assertEqual(sum(len(p["tests"]) for p in data["panels"].values()),8)
        for k,m in data["panels"].items():
            c = m["coverage"]
            self.assertEqual(c["tasks"],17 if k.startswith("airline") else 38)
            self.assertEqual(c["used"],4*c["tasks"])
            self.assertEqual(c["tasks"],c["active_tasks"])
            self.assertLessEqual(m["guard"]["largest_regret_bits"],2+1e-8)
            self.assertTrue(m["unseen"])
            q = m["seen_targets"]/m["targets"]
            for v in m["metrics"].values():
                self.assertAlmostEqual(v["loss"],q*v["seen"]+(1-q)*v["unseen"])
                self.assertEqual(v["wins_for_primary"]+v["losses_for_primary"]+v["ties"],c["tasks"])
            for name,t in m["tests"].items():
                self.assertAlmostEqual(t["mean"],m["metrics"][name]["task"]-
                                       m["metrics"]["primary"]["task"])
                self.assertTrue(t["passed"])
        v = data["panels"]["retail_o4"]["metrics"]
        self.assertLess(v["fixed"]["task"],v["primary"]["task"])
        self.assertTrue(data["passed"])
