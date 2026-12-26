from fractions import Fraction as F
import json
from pathlib import Path
import unittest

HERE = Path(__file__).parent


class Paths(unittest.TestCase):
    def test_exact(self):
        peer = json.loads((HERE.parents[3]/"recheck"/"changes1115.json").read_bytes())
        result = json.loads((HERE/"paths.json").read_bytes())
        for domain in ("airline","retail"):
            record = result[domain]
            for m in ("direct","prior","head_adam","full_bp"):
                self.assertEqual(record["paths"][m]["pooled"]["successful"],peer[domain]["sequence"][m])
            for name in ("all","successful"):
                bp = record["paths"]["full_bp"]["pooled"][name]
                for model, changes in record["vs_bp"][name].items():
                    stats = record["paths"][model]["pooled"][name]
                    counts = changes["neither_bp_arm_both"]
                    self.assertEqual(stats["full"], counts[2]+counts[3])
                    self.assertEqual(bp["full"], counts[1]+counts[3])
                    self.assertEqual(stats["trials"], sum(counts))
                    self.assertEqual(stats["trials"], sum(changes["first_miss_zero_if_full"].values()))
                    self.assertEqual(stats["full"], changes["first_miss_zero_if_full"].get("0",0))
                    mean = F(changes["average_trial_gain"])
                    self.assertAlmostEqual(float(mean), stats["mean_fraction"]-bp["mean_fraction"], places=8)
                    means = list(map(F, changes["task_gain"].values()))
                    self.assertEqual(sum(means)/len(means), F(changes["average_task_gain"]))
                    self.assertEqual(changes["passes"],
                                     min(mean, counts[2]-counts[1])>=0 and mean+counts[2]-counts[1]>0)

    def test_bound(self):
        for d in ("airline","retail"):
            record = json.loads((HERE/"paths.json").read_bytes())[d]
            for name, limits in record["limitations"].items():
                q = limits["compact"]
                for extra in ("previous","clock"):
                    self.assertLessEqual(limits["both"]["minimum_misses"], limits[extra]["minimum_misses"])
                    self.assertLessEqual(limits[extra]["minimum_misses"], q["minimum_misses"])
                for model in record["paths"].values():
                    row = model["pooled"][name]
                    self.assertGreaterEqual(row["steps"]-row["hits"], q["minimum_misses"])
                    self.assertGreaterEqual(row["trials"]-row["full"], q["internally_inconsistent"])


if __name__ == "__main__":
    unittest.main()
