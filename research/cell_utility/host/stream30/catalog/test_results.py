"""Aggregate ledger checks without the source files or any service."""
from collections import Counter
import json
from pathlib import Path
from unittest import TestCase


class Counts(TestCase):
    def setUp(self):
        self.report = json.loads(Path(__file__).with_name("results.json").read_bytes())

    def test_scope(self):
        data = self.report["layers"]
        self.assertEqual(set(data), {who+"_"+layer for who in ("gpt", "claude", "o4")
                                     for layer in ("first", "repeat")})
        for k, v in data.items():
            self.assertEqual(v["trials"], 114 if k.endswith("_first") else 342)
            self.assertTrue(v["trials"] >= v["matched_opening"] >= v["active"])
            self.assertTrue(v["stages"] >= v["active"] and v["multiple"] <= v["stages"])
            self.assertLessEqual(v["multiple"]+v["stages"], v["calls"])
            self.assertLessEqual(sum(n for field, n in v.items() if field.endswith("_stop")),
                                 v["trials"])
            self.assertTrue(0 <= v["recent"] <= v["slot"] <= v["unbounded"] <=
                            v["calls"]-v["stages"])

    def test_totals(self):
        for suffix, expected in (("_first", [342, 309, 133, 140, 34, 184]),
                                 ("_repeat", [1026, 932, 395, 417, 105, 557])):
            values = Counter()
            for k, summary in self.report["layers"].items():
                if k.endswith(suffix):
                    values.update(summary)
            self.assertEqual([values[k] for k in ("trials", "matched_opening", "active", "stages",
                                                  "multiple", "calls")], expected)
            self.assertEqual([values[k] for k in ("recent", "slot", "unbounded")], [0, 0, 0])
