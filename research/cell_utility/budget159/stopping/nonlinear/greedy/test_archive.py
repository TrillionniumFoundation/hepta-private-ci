from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import unittest

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_bytes())


class Archived(unittest.TestCase):
    def test_selection(self):
        lock = read("sequential.json")
        for name, h in lock["sources"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(), h)
        for d, methods in lock["rows"].items():
            ref = methods["conditional"]
            for k in ("greedy", "short"):
                row = methods[k]
                pairs = set(map(tuple, row["info"]["pairs"]))
                self.assertEqual(len(pairs), 64)
                self.assertEqual(len(pairs.intersection(map(tuple, ref["info"]["pairs"]))), row["overlap"])
                self.assertEqual(len(row["info"]["drops"]), 64)
                self.assertAlmostEqual(sum(row["info"]["drops"]), row["direct_drop"], places=7)
                self.assertGreater(row["direct_drop"], ref["direct_drop"])
                self.assertLess(row["normal_residual"], 1e-7)

    def test_report(self):
        obj = read("sequential_scores.json")
        self.assertEqual(obj["lock"], sha256((HERE/"sequential.json").read_bytes()).hexdigest())
        for d in ("airline", "retail"):
            scores = obj[d]["scores"]
            t = read("sequential_time.json")[d]
            for k, rows in t["order_wall_cpu_ns"].items():
                self.assertEqual(sorted(z[0] for z in rows), [0,0,1,1,2,2,3,3])
                self.assertEqual(t["medians_ns"][k], [median(z[i] for z in rows) for i in (1,2)])
            for k, controls in obj[d]["vs"].items():
                for c, diff in controls.items():
                    ds = {}
                    for m in ("claude", "gpt", "mini", "o4"):
                        vals = [Fraction(v, n) for g, v, n in diff[m]["tasks"]]
                        ds[m] = sum(vals)/len(vals)
                        self.assertAlmostEqual(ds[m], scores[k][m]-scores[c][m])
                    passed = min(ds["claude"]+ds["gpt"], ds["mini"], ds["o4"]) >= 0
                    self.assertEqual(passed, obj[d]["quality"][k][c])
                    if c == "full_bp":
                        quick = t["medians_ns"][k][0] < t["medians_ns"][c][0]
                        self.assertEqual(passed and quick, t["joint"][k])


if __name__ == "__main__":
    unittest.main()
