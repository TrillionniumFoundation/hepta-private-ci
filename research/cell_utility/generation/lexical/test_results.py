"""Independent arithmetic checks on aggregate reports. No archive required."""
import json
import unittest

from .audit import HERE, report


class Summaries(unittest.TestCase):
    def test_primary(self):
        summary = report()
        self.assertEqual(sum(v["resources"]["fits"] for v in summary.values()),48)
        self.assertEqual(sum(v["resources"]["word_draws"] for v in summary.values()),16846848)
        results = json.loads((HERE/"results.json").read_text())
        discount = json.loads((HERE.parent/"discount/results.json").read_text())
        for domain,row in results.items():
            panel = row["panel"]
            self.assertEqual(panel["first"],4*panel["tasks"])
            self.assertEqual(panel["first"],panel["first_tool"]+panel["first_reply"])
            self.assertEqual(panel["trials"],panel["first"])
            self.assertEqual(row["metrics"]["always"]["first"],panel["first_reply"])
            for k,v in row["metrics"].items():
                if k.startswith("kn"):
                    old_name = k.replace("kn90","KN90").replace("kn75","KN")
                    old = discount["panels"][domain+"_o4"]["metrics"][old_name]
                    self.assertAlmostEqual(v["language"],old["macro"],places=9)
                    self.assertAlmostEqual(v["unseen_reply"]["bits_per_symbol"],old["unseen"],places=9)

    def test_online(self):
        base = json.loads((HERE/"results.json").read_text())
        data = json.loads((HERE/"reply/results.json").read_text())
        self.assertEqual(set(data),set(base))
        for domain,item in data.items():
            self.assertEqual(set(item["pairs"]),{"A","B"})
            n = base[domain]["panel"]["tasks"]
            for pair in item["pairs"].values():
                metrics = pair["metrics"]
                tests = pair["tests"]
                proof = pair["decomposition"]
                self.assertLess(pair["worst_identity_error"],1.e-7)
                self.assertLessEqual(proof["overhead"],proof["upper_bound"]+1.e-10)
                self.assertAlmostEqual(proof["oracle"]+proof["overhead"],
                                       metrics["online"]["language"],places=9)
                for side,parent in zip(("left","right"),pair["parents"],strict=True):
                    self.assertAlmostEqual(metrics[side]["language"],
                                           base[domain]["metrics"][parent]["language"],places=9)
                    self.assertAlmostEqual(proof[side+"_gain_possible"]-proof["overhead"],
                                           tests[side]["difference"],places=9)
                self.assertAlmostEqual(metrics["online"]["opening"]["bits_per_block"],
                                       metrics["fixed"]["opening"]["bits_per_block"],places=9)
                for key,s in tests.items():
                    self.assertAlmostEqual(metrics[key]["language"]-metrics["online"]["language"],
                                           s["difference"],places=9)
                    self.assertEqual(s["passed"],s["interval"][0]>0)
                    self.assertEqual(s["ties"]+s["wins"]+s["losses"],n)
                self.assertEqual(pair["beats_both"],tests["left"]["passed"] and tests["right"]["passed"])
                self.assertEqual(pair["beats_all"],pair["beats_both"] and tests["fixed"]["passed"])


if __name__=="__main__":
    unittest.main()
