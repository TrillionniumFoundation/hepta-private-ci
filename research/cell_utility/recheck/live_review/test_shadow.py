"""Independent deletion and same-request controls."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("local_shadow", HERE/"shadow.py")
sh = module_from_spec(spec)
spec.loader.exec_module(sh)


class Shadow(unittest.TestCase):
    def test_drop_against_full_refit(self):
        rows = [[31, 0, 31], [0, 31, 31], [20, -8, 31], [21, -6, 31]]
        prior = [[.25, 0, 0], [0, -.125, .75]]
        for strength in (4, 64):
            model = sh.Head(strength, prior)
            for i, x in enumerate(rows):
                self.assertEqual(model.accept(i, x, i%2), 1)
                self.assertEqual(model.accept(i, x, i%2), 0)
            for i, x in enumerate(rows):
                refit = sh.Head(strength, prior)
                for j, z in enumerate(rows):
                    if j != i:
                        refit.accept(j, z, j%2)
                observed = model.pair(i, x)[1]
                expected = refit.pair(i, x)[0]
                self.assertLess(max(abs(a-b) for a, b in zip(observed, expected)), 1e-13)

    def test_same_feature_distinct_identity(self):
        model = sh.Head(4, [[0., 0.], [0., 0.]])
        x = [31, 31]
        model.accept(0, x, 1)
        full, without = model.pair(0, x)
        self.assertGreater(full[1], 0)
        self.assertAlmostEqual(without[1], 0)
        self.assertEqual(model.pair(1, x), (full, full))

    def test_drift_counterexample(self):
        # Previously correct target 1 is now wrong. A zero prior prefers 0.
        model = sh.Head(4, [[0., 0.], [0., 0.]])
        model.accept(0, [31, 31], 1)
        live, drop = model.pair(0, [31, 31])
        self.assertEqual(sh.select(live, None, []), 1)
        self.assertEqual(sh.select(drop, None, []), 0)

    def test_causal(self):
        results = json.loads((HERE/"causal.json").read_bytes())
        for teacher, expected in zip("sqm", [(367, 83), (386, 210), (372, 286)]):
            hits = results[teacher]["hits"]
            self.assertEqual((hits["single"], hits["both"]), expected)
            self.assertEqual(hits["terminal_drop"], hits["both_drop"])
            self.assertEqual(hits["memo_route"], hits["memo_leaf"])
        self.assertEqual(results["refits_below_1e_minus_11"], {"route": 97, "leaf": 97})

    def test_no_same_label_harm(self):
        for source in ("shadow.json", "causal.json"):
            data = json.loads((HERE/source).read_bytes())
            for k in "sqm":
                counts = data[k]["first_only_second_only_any_change"]
                for label in ("single", "both", "terminal"):
                    self.assertEqual(counts[label+"_vs_"+label+"_drop"][1], 0)

    def test_matched_counts(self):
        results = json.loads((HERE/"shadow.json").read_bytes())
        for teacher, expected in zip("sqm", [(364, 145), (371, 290), (380, 333)]):
            row = results[teacher]
            hits = row["hits"]
            self.assertEqual((hits["single"], hits["both"]), expected)
            for field, (won, lost, changed) in row["first_only_second_only_any_change"].items():
                a, b = field.split("_vs_")
                self.assertEqual(hits[a]-hits[b], won-lost)
                self.assertLessEqual(won+lost, changed)
            if teacher == "s":
                for key in ("single", "both", "terminal"):
                    self.assertEqual(hits[key], hits[key+"_drop"])


if __name__ == "__main__":
    unittest.main()
