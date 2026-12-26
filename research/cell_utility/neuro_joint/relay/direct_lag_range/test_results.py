import unittest
from .run import root,lock,DOMAINS
from .sweep import HOUR
from .report import read


class Ranges(unittest.TestCase):
    def test_sealed(self):
        record = read("decisions.json")
        results = read("results.json")
        self.assertEqual(record["source"],lock())
        self.assertEqual(results["source"],lock())
        self.assertEqual(results["prior"],root(record))
        for d in DOMAINS:
            for name,row in record["roster"][d].items():
                self.assertLessEqual(row["intervals"],row["candidate_boundaries"]+1)
                for field in ("intervals","segments","distinct","first_change_after"):
                    self.assertEqual(row[field],results["panels"][d][name][field])

    def test_coverage(self):
        panels = read("results.json")["panels"]
        for d,arms in panels.items():
            for name,row in arms.items():
                self.assertLessEqual(row["distinct"],row["segments"])
                self.assertLessEqual(row["segments"],row["intervals"])
                if name.startswith("cold"):
                    self.assertEqual(row["intervals"],1)
                    self.assertEqual(row["fields"]["consumed"]["max"],0)
                for x in row["fields"].values():
                    self.assertTrue(0<=x["max_width"]<=HOUR)
                    self.assertLess(x["increases"]+x["decreases"],row["intervals"])
                    for b in x.get("benchmarks",{}).values():
                        self.assertEqual(b["win_us"]+b["tie_us"]+b["loss_us"],HOUR)
                if d=="pooled":
                    a,b = [panels[k][name] for k in DOMAINS]
                    self.assertLessEqual(row["intervals"],a["intervals"]+b["intervals"]-1)
                    self.assertLessEqual(row["fields"]["solved"]["max"],
                                         a["fields"]["solved"]["max"]+b["fields"]["solved"]["max"])


if __name__=="__main__":
    unittest.main()
