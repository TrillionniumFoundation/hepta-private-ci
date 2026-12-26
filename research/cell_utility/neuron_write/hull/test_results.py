from pathlib import Path
from hashlib import sha256
import json
import unittest


class Reproduction(unittest.TestCase):
    def setUp(self):
        self.p = Path(__file__).parent
        self.r = json.loads((self.p/"results.json").read_bytes())
        self.t = json.loads((self.p/"timing.json").read_bytes())

    def test_inputs(self):
        self.assertTrue(self.r["restored"])
        for path,digest in self.r["code"].items():
            self.assertEqual(sha256((self.p.parent/path).read_bytes()).hexdigest(),digest)
        prior = json.loads((self.p.parent/"joint/results.json").read_bytes())
        for key,arm in (("bp","bp"),("equality","shared")):
            self.assertEqual(self.r["methods"][key]["test"],prior["methods"][arm]["test"])

    def test_certificates(self):
        for method,d in (("normalized",8),("raw",8),("loose",4),("tight",16)):
            row = self.r["methods"][method]
            for u in row["info"]["units"]:
                self.assertAlmostEqual(sum(u["weights"]),1)
                self.assertGreaterEqual(min(u["weights"]),0)
                self.assertLess(abs(u["projected_gap"]),1e-8)
                self.assertAlmostEqual(u["normal_norm"]*u["squared_norm"]**.5,8+d)
                self.assertLess(u["actual_positive_error"],.001)
                self.assertLessEqual(u["actual_worst_negative"],-d+.001)
                self.assertEqual(u["violations"],0)

    def test_measurement(self):
        for key,m in self.r["methods"].items():
            scores = m["test"]
            self.assertEqual(scores["hits"],sum(i[0] for i in scores["per_task"]))
            self.assertEqual(scores["prefixes"],sum(i[1] for i in scores["per_task"]))
            self.assertEqual(m["deployed"],scores if m["accepted"] else self.r["original"])
            for unit in ("cpu_ms","wall_ms"):
                self.assertEqual(sorted(t[key][unit] for t in self.t["rounds"][1:])[1],
                                 self.t["summary"][key][unit])
        self.assertFalse(self.r["quality"]["prefixes"])
