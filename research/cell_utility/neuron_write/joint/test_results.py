from hashlib import sha256
import json
from pathlib import Path
import unittest


class JointStudy(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).parent
        self.r = json.loads((self.root/"results.json").read_bytes())
        self.t = json.loads((self.root/"timing.json").read_bytes())

    def test_commit(self):
        self.assertTrue(self.r["restored"])
        for path, digest in self.r["code"].items():
            self.assertEqual(sha256((self.root.parent/path).read_bytes()).hexdigest(),digest)
        for method, row in self.r["methods"].items():
            self.assertEqual(row["accepted"], row["dev"]["hits"] == 6 and row["dev"]["kept"] >= 11)
            self.assertEqual(row["deployed"], row["test"] if row["accepted"] else self.r["original"])
            for panel in ("dev","test"):
                r = row[panel]
                self.assertLess(r["cache_error"],.005)
                self.assertEqual([sum(k) for k in zip(*r["per_task"])],[r["hits"],r["prefixes"]])

    def test_impact(self):
        full = self.r["methods"]["shared"]
        self.assertEqual(full["gates"]["active_elsewhere"],0)
        self.assertLess(full["gates"]["max_negative_error"],.00001)
        self.assertEqual(self.r["ablation"]["prefix"][-1]["score"],full["test"])
        for name, group in self.r["ablation"].items():
            self.assertEqual(len(group),6)
            for row in group:
                self.assertEqual([i for i,r in enumerate(row["score"]["per_task"]) if r[0]],row["retained"])
        self.assertFalse(self.r["quality"]["prefixes"])
        self.assertFalse(self.r["quality"]["kl"])

    def test_charges(self):
        for name, summary in self.t["summary"].items():
            for unit, claimed in summary.items():
                rounds = [x[name][unit] for x in self.t["clocks"][1:]]
                self.assertEqual(sorted(rounds)[1], claimed["median"])
        self.assertTrue(self.t["faster"])
