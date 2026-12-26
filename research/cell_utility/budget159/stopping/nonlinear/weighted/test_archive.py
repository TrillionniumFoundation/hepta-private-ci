import json
from hashlib import sha256
from pathlib import Path
from statistics import median
import unittest

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_bytes())


class Archive(unittest.TestCase):
    def test_materials(self):
        for path, dig in read("weighted.json")["code"].items():
            self.assertEqual(sha256((HERE/path).read_bytes()).hexdigest(), dig)
        self.assertEqual(sha256((HERE/"weighted.json").read_bytes()).hexdigest(), read("weighted_scores.json")["lock"])

    def test_controls(self):
        for dom, data in read("weighted.json")["fits"].items():
            row = read("weighted_scores.json")[dom]
            t = read("weighted_time.json")[dom]
            self.assertEqual(row["scores"]["row"], row["scores"]["greedy"])
            self.assertEqual(set(data), {"row","source","task","both"})
            for name, study in data.items():
                for stage in ("first_two", "all_three"):
                    self.assertEqual(study[stage]["different_q24"], 0)
                    self.assertEqual(study[stage]["different_dev"], 0)
                    self.assertLess(study[stage]["maximum"], 1e-8)
                self.assertEqual(row["different_central"][name], 0)
                self.assertEqual(study["bytes"], [82610 if dom=="airline" else 83642]*3)
                self.assertEqual(sum(f["mass"] for f in study["coverage"]), sum(f["rows"] for f in study["coverage"]))
                runs = t["runs"][name]
                self.assertEqual(sorted(r["position"] for r in runs), [0,0,1,1,2,2,3,3])
                self.assertEqual(t["medians"][name]["total_ns"], [median(r["total_ns"][i] for r in runs)
                                                                   for i in (0,1)])
                for i in (0,1):
                    for r in runs:
                        self.assertEqual(r["send_ns"][i]+r["receive_ns"][i], r["total_ns"][i])
                passed = all(row["scores"][name][k] >= row["scores"]["full_bp"][k] for k in ("old","new","o4"))
                self.assertEqual(passed, row["passes"][name])
            self.assertFalse(row["passes"]["both"])


if __name__ == "__main__":
    unittest.main()
