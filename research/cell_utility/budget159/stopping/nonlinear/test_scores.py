"""Verify the archived task arithmetic and ordering independently of the peer code."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import unittest

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_bytes())


class Audit(unittest.TestCase):
    def test_lock(self):
        lock = read("edits.json")
        for k, v in {**lock["sources"], "inputs.json": lock["inputs"],
                     "edits.json": read("scores.json")["lock"]}.items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(), v)

    def test_paired(self):
        for d in ("airline", "retail"):
            obj = read("scores.json")[d]
            for k, controls in obj["vs"].items():
                for c, comparisons in controls.items():
                    diffs, n = {}, 0
                    for m in ("claude", "gpt", "mini", "o4"):
                        p = comparisons[m]
                        self.assertEqual(obj["tasks"], len({g for g, _, _ in p["tasks"]}))
                        self.assertEqual(obj["tasks"], len(p["tasks"]))
                        self.assertTrue(all(abs(w) <= j and j > 0 for g, w, j in p["tasks"]))
                        n += sum(j for g, w, j in p["tasks"])
                        ds = [Fraction(w, j) for g, w, j in p["tasks"]]
                        diffs[m] = sum(ds)/len(ds)
                        self.assertEqual(str(diffs[m]), p["exact"])
                        self.assertEqual(p["up_equal_down"],
                                         [sum((z > 0)-(z < 0) == s for z in ds) for s in (1,0,-1)])
                        self.assertAlmostEqual(float(diffs[m]), obj["metrics"][k][m]-obj["metrics"][c][m])
                    self.assertEqual(n, obj["events"])
                    old = (diffs["claude"]+diffs["gpt"])/2
                    self.assertEqual(str(old), comparisons["old"])
                    if c == "full_bp":
                        self.assertEqual(obj["quality_gate"][k], min(old, diffs["mini"], diffs["o4"]) >= 0)

    def test_speed(self):
        for d in ("airline", "retail"):
            t, s = read("timing.json")[d], read("scores.json")[d]
            self.assertEqual(len(t["runs"]), 5)
            for name, runs in t["runs"].items():
                self.assertEqual(sorted(r["index"] for r in runs), sorted(list(range(5))*2))
                for k in t["median"][name]:
                    self.assertEqual(t["median"][name][k], [median(v) for v in zip(*(r[k] for r in runs))])
                for r in runs:
                    self.assertEqual(r["with_prep_ns"], [sum(z) for z in zip(t["features_ns"], t["prior_ns"],
                                                                            r["selected_ns"])])
                if name in t["joint_gate"]:
                    a, b = [t["median"][m]["selected_ns"][0] for m in (name, "full_bp")]
                    self.assertEqual(t["joint_gate"][name], a < b and s["quality_gate"][name])


if __name__ == "__main__":
    unittest.main()
