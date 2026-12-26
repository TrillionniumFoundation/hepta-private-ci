from hashlib import sha256
from pathlib import Path
import json
import unittest


class Checks(unittest.TestCase):
    def setUp(self):
        self.here = Path(__file__).parent
        self.data = json.loads((self.here/"results.json").read_bytes())
        self.timing = json.loads((self.here/"timing.json").read_bytes())

    def test_ledger(self):
        for name, digest in self.data["code"].items():
            self.assertEqual(sha256((self.here.parent/name).read_bytes()).hexdigest(), digest)
        self.assertTrue(self.data["restored"])
        self.assertEqual(len(self.data["rows"]), 6)
        for row in self.data["rows"]:
            for k, m in row["methods"].items():
                self.assertLessEqual(m["changed"], 257)
                self.assertLess(m["cache_max_logit_error"], .005)
                self.assertEqual(m["deployed"], m["test"] if m["accepted"] else row["original"])
                if k != 'cached_bp':
                    info = m["info"]
                    self.assertEqual(info["backward"], 0)
                    self.assertLessEqual(len(info["steps"]), 64)
                    self.assertTrue(all(i in range(4) and j in range(50304) and old < .5
                                        for i, j, old, new in info["steps"]))
                    count = sum(new < .9999 for i,j,old,new in info["steps"])
                    self.assertEqual(count, info["violations"])
                    if k != "flat":
                        self.assertEqual(count, 0)

    def test_totals(self):
        for k, total in self.data["summary"].items():
            group = [r["methods"][k] for r in self.data["rows"]]
            for field in ("accepted", "positive_keep"):
                self.assertEqual(total[field], sum(r[field] for r in group))
            for part in ("test", "deployed"):
                for metric, stored in total[part].items():
                    value = sum(r[part][metric] for r in group)
                    self.assertEqual(stored, value/len(group) if metric == "kl" else value)
        self.assertFalse(self.data["quality"]["kl"])
        self.assertEqual(self.data["summary"]["flat"]["violations"], 20)

    def test_time(self):
        for name in self.data["summary"]:
            for unit in ("cpu_ms", "wall_ms"):
                values = [sum(task[i][name][unit] for task in self.timing["tasks"])
                          for i in range(4)]
                self.assertEqual(sorted(values[1:])[1], self.timing["summary"][name][unit]["median"])
