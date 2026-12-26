from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import unittest

HERE = Path(__file__).parent


def read(file):
    return json.loads((HERE/file).read_bytes())


class Study(unittest.TestCase):
    def test_models(self):
        data = read("memory.json")
        for p, h in data["code"].items():
            self.assertEqual(sha256((HERE/p).read_bytes()).hexdigest(), h)
        self.assertEqual(sha256((HERE/"memory.json").read_bytes()).hexdigest(), read("memory_eval.json")["lock"])
        for d, trials in data["selections"].items():
            self.assertEqual(trials["both"]["shapes"], trials["expanded_bp"]["shapes"])
            self.assertEqual(trials["both"]["shapes"][1],[163,64])
            for k, row in trials.items():
                self.assertEqual(row["parameters"], sum(a*b for a,b in row["shapes"]))
                self.assertEqual(row["step"], max(sorted(map(int,row["dev"])), key=lambda n:
                                  row["dev"][str(n)]["old"]+row["dev"][str(n)]["new"]))
            t = read("memory_time.json")[d]
            for k, picks in t["runs"].items():
                self.assertEqual(len(picks),8)
                for key in ("selected_ns","last_ns"):
                    self.assertEqual(t["medians"][k][key], [median(r[key][j] for r in picks) for j in (0,1)])

    def test_pairing(self):
        for d in ("airline","retail"):
            record = read("memory_eval.json")[d]
            x = record["actions"]
            for m, controls in record["comparisons"].items():
                for c, diff in controls.items():
                    def stats(k):
                        return record["paths"][k]["successful"]
                    p = diff["prefix"]
                    counts = p["neither_bp_arm_both"]
                    self.assertEqual(sum(counts),stats(m)["trials"])
                    self.assertEqual(counts[1]+counts[3],stats(c)["full"])
                    self.assertEqual(counts[2]+counts[3],stats(m)["full"])
                    a = F(p["average_trial_gain"])
                    self.assertAlmostEqual(float(a),stats(m)["mean_fraction"]-stats(c)["mean_fraction"], places=8)
                    b = counts[2]-counts[1]
                    self.assertEqual(p["passes"],min(a,b)>=0 and a+b>0)
                    self.assertEqual(diff["action_gate"],all(x[m][w]>=x[c][w] for w in ("old","new","o4")))
            self.assertFalse(record["comparisons"]["both"]["none"]["prefix"]["passes"])
            same = record["comparisons"]["both"]["expanded_bp"]
            self.assertTrue(same["prefix"]["passes"] and same["action_gate"])


if __name__ == "__main__":
    unittest.main()
