"""Aggregate consistency independent of any task file, process or model state."""
from collections import Counter
import json
from pathlib import Path
import unittest

from .summary import summary, price_fixed, wire


def total(records):
    out = Counter()
    for record in records:
        out.update(record)
    return out


class Aggregate(unittest.TestCase):
    def setUp(self):
        self.records = json.loads((Path(__file__).parent/"results.json").read_text())
        self.report = summary(self.records)
        self.primary = [d["primary"] for d in self.records["domains"].values()]
        self.controls = [d["controls"] for d in self.records["domains"].values()]

    def test_measurements(self):
        met = self.report["metrics"]
        for name, errors, prepared, payload, business in (
                ("L", 148, 39, 46, 454), ("B", 134, 107, 46, 454), ("M", 126, 101, 43, 451),
                ("L_fixed", 149, 0, 43, 451), ("L_pooled", 130, 143, 48, 456)):
            row = met[name]
            self.assertEqual([row[k] for k in ("wrong","prepared","payload","business","decisions")],
                             [errors, prepared, payload, business, 254])
        self.assertEqual(met["L_packed"]["business"], 478)
        self.assertEqual(met["host"], dict(absent=0, decisions=254, wrong=152))
        self.assertEqual(met["L_fixed"]["brier"], 0.25)
        pair = self.report["paired"]["B_L"]
        self.assertEqual(pair, dict(corrected=41, lost=27, equal=18, more=3, fewer=3,
                                    payload_changes=24, saved_bytes=0, scores=212, vectors=24))
        self.assertEqual([x["paired"]["B_L"]["corrected"]-x["paired"]["B_L"]["lost"]
                          for x in self.primary], [14, 0])

    def test_scope_and_application(self):
        volume = total(d["sample"] for d in self.primary)
        self.assertEqual([volume[k] for k in ("served","windows","events","functions")], [24,105,254,149])
        for d in self.primary:
            for part in "LMB":
                self.assertEqual(d["training"][part+"_prefix"], dict(functions=0, rounds=12, windows=12))
                self.assertEqual(d["metrics"][part]["prefix_changes"], 12)
            self.assertEqual(d["reader"]["stats"]["parallel"], 0)
            self.assertEqual(d["costs"]["expired_prefix"]["n"], 36)
            self.assertEqual(d["costs"]["repeat"]["n"], 132)
        for control in self.controls:
            self.assertEqual(control["reader"]["stats"]["deliveries"], 11)
            for tag, n in dict(denied_model=5, denied_epoch=5, expired_source=2, expired_reader=2,
                               conflict=3, equal_values_old_epoch=1, no_release=1).items():
                self.assertEqual(control["costs"][tag]["n"], n)
        self.assertEqual(total(x["reader"]["stats"] for x in self.primary),
                         dict(deliveries=264, windows=1155, events=2794, calls=1639, parallel=0))

    def test_separate_costs(self):
        parts = self.report["metrics"]
        for name, threshold in zip("LBM", [310,311,275]):
            row = parts[name]
            self.assertEqual(row["break_even"], threshold)
            gain = row["saved_direct"]
            self.assertLessEqual(gain*(threshold-1), row["registration"])
            self.assertGreater(gain*threshold, row["registration"])
        self.assertEqual(price_fixed(0,1)["break_even"], None)
        self.assertEqual(price_fixed(2,4)["break_even"], 3)
        self.assertEqual(wire(total(v for p in self.primary for v in p["costs"].values())), 43311)
        self.assertEqual(wire(total(v for p in self.controls for v in p["costs"].values())), 16553)
        rust = total(p["native"][part+"_all"] for p in self.primary for part in "LMB")
        rust.update(total(p["reader"]["work"] for p in self.primary))
        self.assertEqual((rust["Learn_processes"],rust["Score_processes"]), (152,360))
        self.assertEqual(sum(rust[k] for k in ("Learn_in","Learn_out","Score_in","Score_out")), 63816)

    def test_corrupt_aggregate(self):
        self.primary[0]["metrics"]["B_alt"]["wrong"] += 1
        with self.assertRaises(ValueError):
            summary(self.records)
