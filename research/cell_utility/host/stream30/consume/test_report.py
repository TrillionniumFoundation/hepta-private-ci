"""No SDK needed. Check every deployment, ablation, budget and read-back count."""
from pathlib import Path
import json
from unittest import TestCase


class Totals(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path(__file__).with_name("results.json").read_text())

    def test_panel(self):
        x = self.data
        self.assertEqual(x["runners"], 1926)
        self.assertEqual(x["withdrawn"], 7)
        self.assertEqual(len(x["training"]["units"]), 6)
        self.assertEqual(set(x["panel"]), {f"{s}_{d}_{r}" for s in (1, 6)
                                          for d in (0, 12) for r in (0, 1)})
        total = 0
        for group, panel in x["panel"].items():
            self.assertEqual(set(panel), set("DLUGFRSCBX"))
            dynamic = group[0] == "6"
            for mode, row in panel.items():
                counts = row["meter"]
                self.assertEqual(len(row["catalog"]), 1+int(dynamic))
                self.assertEqual(counts["accepted"], 24)
                self.assertEqual(counts.get("replayed", 0), 0)
                self.assertEqual(row["service_total"], row["first_part"]+row["shifted"])
                self.assertGreater(row["wall"], row["service_total"])
                self.assertGreater(row["cpu"], 0)
                self.assertGreater(row["service_median"], 0)
                total += counts["accepted"]
                if mode == "D":
                    self.assertEqual(counts["demand"], 24)
                elif mode == "G":
                    self.assertEqual(counts.get("peak", 0), 0)
                else:
                    self.assertEqual(counts.get("hits", 0)+counts.get("demand", 0), 24)
                    self.assertLessEqual(counts["peak"], 36 if dynamic and mode == "U" else 6)
                    self.assertEqual(counts.get("spec", 0),
                                     counts.get("taken", 0)+counts.get("unused", 0))
                    self.assertLessEqual(counts.get("early", 0), counts.get("taken", 0))
                    self.assertEqual(sum(counts.get(k, 0) for k in ("spec", "warm", "demand")),
                                     sum(counts.get(k, 0) for k in ("obsolete", "evicted", "withdrawn")))
                if mode == "U":
                    self.assertEqual(counts["warm"], 72 if dynamic else 6)
                if mode in "FRSCBX":
                    self.assertEqual(sum(counts.get(k, 0) for k in ("right", "wrong", "abstain", "late")), 24)
        self.assertEqual(total, 1920)
        self.assertEqual(total, x["measured"])

    def test_attribution(self):
        a = self.data["ablation"]
        self.assertEqual(len(a["omit"]), 6)
        self.assertEqual(len(a["prefix"]), 7)
        self.assertEqual(a["prefix"][0]["abstain"], 24)
        self.assertEqual(a["prefix"][-1]["different"], 0)
        for item in a["omit"]+a["prefix"]:
            self.assertLessEqual(item["shifted"], 6)
            self.assertLessEqual(item["main"], 18)
            self.assertLessEqual(item["abstain"]+item["main"]+item["shifted"], 24)
        c = self.data["control"]
        self.assertEqual(c["denied"], 1)
        self.assertEqual(c["staged"], c["charges"].get("invalidated", 0))
        self.assertEqual(c["charges"]["accepted"], 1)
        self.assertEqual(c["charges"]["replayed"], 1)
        self.assertEqual(c["charges"]["stopped"], 1)
