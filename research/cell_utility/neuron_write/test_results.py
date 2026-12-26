from hashlib import sha256
import json
from pathlib import Path
import unittest


class Evidence(unittest.TestCase):
    def setUp(self):
        self.here = Path(__file__).parent
        self.data = json.loads((self.here/"results.json").read_bytes())
        self.clocks = json.loads((self.here/"timing.json").read_bytes())

    def test_source(self):
        for k, digest in self.data["code"].items():
            self.assertEqual(sha256((self.here/k).read_bytes()).hexdigest(), digest)
        self.assertTrue(self.data["restored"])
        self.assertEqual(len(self.data["rows"]), 6)
        for row in self.data["rows"]:
            self.assertEqual(row["prior_bp"]["hit_delta"], 0)
            self.assertEqual(row["prior_bp"]["prefixes_delta"], 0)
            self.assertEqual(row["prior_bp"]["last_loss_delta"], 0)
            for method, m in row["methods"].items():
                self.assertEqual(m["accepted"], bool(m["dev"]["hit"] and m["dev"]["kept"] >= 11))
                self.assertEqual(m["deployed"], m["test"] if m["accepted"] else row["original"])
                self.assertLessEqual(m["changed"], 257)
                self.assertLess(m["cache_max_logit_error"], .005)
                if method in ("random", "direct"):
                    self.assertEqual(m["info"]["backward"], 0)
                    self.assertEqual(m["info"]["rank"], 16)
                    self.assertLess(max(m["info"]["errors"]), .001)

    def test_totals(self):
        for key, summary in self.data["summary"].items():
            for part in ("test", "deployed"):
                for metric, recorded in summary[part].items():
                    total = sum(row["methods"][key][part][metric] for row in self.data["rows"])
                    self.assertEqual(recorded, total/6 if metric == "kl" else total)
        self.assertEqual(self.data["quality"], dict(keep=True, hit=False, prefixes=False, kl=False))

    def test_charges(self):
        for k in ("cpu_ms", "wall_ms"):
            for name in ("direct", "cached_bp"):
                costs = [sum(a["pairs"][r][name][k]+a["pairs"][r][name+"_capture"][k]
                             for a in self.clocks["tasks"]) for r in range(3)]
                self.assertEqual(sorted(costs)[1], self.clocks["summary"][k][name]["median"])
