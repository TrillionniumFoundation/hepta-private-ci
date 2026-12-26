from fractions import Fraction as F
import json,unittest
from .report import read
from .run import HERE,root,lock
from .hull import slopes


class Results(unittest.TestCase):
    def test_inputs(self):
        result = read()
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["prior"],root(json.loads((HERE/"../direct_poll_tree/results.json").read_bytes())))

    def test_chains(self):
        for name,r in read()["panels"].items():
            thresholds = []
            for label in ("fixed","shared","separate"):
                h = r[label]
                self.assertEqual(slopes(h["vertices"]),list(map(F,h["intercepts"])))
                thresholds.append(F(h["threshold"]))
            self.assertEqual(sorted(thresholds),thresholds)
            self.assertEqual(F(r["ratio"][-1][0]),thresholds[1])
            for w in r["checks"].values():
                self.assertEqual(sum(map(F,w["share"])),1)
                self.assertEqual(F(w["gross"])-F(w["price"])*(F(w["wire"])+F(w["rounds"])),F(w["mean"]))
                self.assertLessEqual(F(w["worst"]),F(w["mean"]))
            self.assertEqual(F(r["checks"]["break"]["mean"]),0)


if __name__=="__main__":
    unittest.main()
