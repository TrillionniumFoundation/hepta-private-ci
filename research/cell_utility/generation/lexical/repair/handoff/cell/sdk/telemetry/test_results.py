"""Check released data-independent totals, budget arithmetic and sensitivity."""
from collections import Counter
import unittest
from .summary import load, summary, combine, MAIN


class Results(unittest.TestCase):
    def setUp(self):
        self.fixed = load("lock.json")
        self.scores = load("results.json")
        self.alerts = load("alerts.json")

    def test_partition(self):
        self.assertEqual(set(self.scores["targets"]), set(self.fixed["archives"]))
        self.assertEqual(set(self.scores["targets"]), set(self.alerts))
        for rows, n, events, errors in ((self.fixed["archives"], 74, 52648, 543),
                                      (self.scores["audit"], 40, 26854, 237)):
            self.assertEqual(len(rows), 18)
            self.assertEqual(sum(t["replies"] for t in rows.values()), events)
            self.assertEqual(sum(t["errors"] for t in rows.values()), errors)
            for row in rows.values():
                self.assertEqual(row["trials"], 4*n)
                self.assertEqual(row["requests"], row["replies"]+row["unfinished"])
        for archive in self.fixed["sources"].values():
            for arm, row in archive.items():
                ds = combine(row["detail"].values())
                self.assertEqual(ds["tasks"], 37 if arm == "L" else 74)
                self.assertEqual(ds["trials"], 4*ds["tasks"])
                self.assertEqual(row["events"], ds["events"])
                if arm != "L":
                    self.assertEqual(row["matched"], archive["LL"]["matched"])

    def test_replay(self):
        for key, target in self.scores["targets"].items():
            audit = self.scores["audit"][key]
            controls = self.alerts[key]
            self.assertEqual(controls["coverage"]["unknown"], audit["outside"])
            self.assertEqual(controls["coverage"]["events"], target["events"])
            self.assertEqual(controls["coverage"]["errors"], target["errors"])
            self.assertEqual(controls["metadata"]["methods"], target["directory"])
            self.assertEqual(target["events"], audit["replies"])
            self.assertEqual(target["errors"], audit["errors"])
            self.assertEqual(target["histogram"], 34)
            self.assertEqual(target["fixed"]["log"], 25+(3*target["events"]+7)//8)
            for kind, row in target["models"].items():
                self.assertEqual(row["events"], target["events"])
                self.assertEqual(row["errors"], target["errors"])
                self.assertEqual(row["misses"]+row["hits"], row["errors"])
                self.assertLessEqual(row["hits"], row["alerts"])
                self.assertLessEqual(row["alerts"], row["trials"])
                self.assertLessEqual(row["hits"], controls["coverage"]["trials_with_error"])
                self.assertEqual(row["first_hits"], controls["rules"]["first"]["hits"])
                self.assertEqual(row["trials"], controls["coverage"]["nonempty_trials"])
                wire = Counter(row["bytes"])
                self.assertEqual(wire["cold"], wire["log"]+wire["seed"]+wire["uplink"])
                source = dict(static="LL", mixed_LL="LL", mixed_LAB="LAB").get(kind, kind)
                profile = self.fixed["sources"][key].get(source)
                if profile:
                    self.assertEqual(wire["uplink"], sum(6+v for v in profile["remote_sizes"]))
                    self.assertEqual(wire["seed"], profile["pooled_size"]+6)
                else:
                    self.assertEqual(wire["seed"]+wire["uplink"], 0)
                # Termination plus byte alignment, with small finite-precision range rounding.
                self.assertLess(abs((wire["log"]-25)*8-row["bits"]), 11)

    def test_summary(self):
        expected = summary()
        self.assertEqual(expected, load("summary.json"))
        self.assertEqual(expected["main"]["models"]["LL"]["cold"], 768)
        self.assertEqual(expected["main"]["models"]["LAB"]["cold"], 1293)
        self.assertEqual(expected["main"]["rules"]["either"]["hits"], 56)
        self.assertEqual(expected["other"]["rules"]["either"]["hits"], 1)
        for panel in ("main", "other"):
            rows = expected[panel]
            self.assertLessEqual(rows["best_fixed_bits"]["history"], rows["best_fixed_bits"]["method"])
            self.assertLessEqual(rows["best_fixed_bits"]["method"], rows["best_fixed_bits"]["all"])
            for rule in rows["rules"].values():
                counts = Counter(rule)
                self.assertLessEqual(counts["hits"], counts["alerts"])
                self.assertEqual(counts["hits"]+counts["missed"], rows["records"]["errors"])

    def test_sensitivity(self):
        controls = self.scores["sensitivity"]
        for key in MAIN:
            original = self.scores["targets"][key]
            for branch in controls.values():
                scores = branch["result"][key]
                self.assertEqual(len({s["events"] for s in scores.values()}), 1)
                self.assertLessEqual(scores["online"]["events"], original["events"])
            match = controls["matched"]["result"][key]
            self.assertEqual(match["LL"]["training"], match["LAB"]["training"])
            self.assertEqual(match["LL"]["training"], match["LBA"]["training"])
            self.assertEqual(match["online"]["length"]+25, original["models"]["online"]["bytes"]["log"])
            self.assertEqual(match["online"]["hits"], original["models"]["online"]["hits"])
        for side in ("train", "score"):
            self.assertEqual(controls["cross"]["removed"][side], controls["cross_reverse"]["removed"][side])
            self.assertLessEqual(controls["task"]["removed"][side], controls["archive"]["removed"][side])
