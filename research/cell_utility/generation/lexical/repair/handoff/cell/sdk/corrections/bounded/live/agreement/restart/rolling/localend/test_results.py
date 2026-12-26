"""Independent accounting from stage labels, not from timed functions."""
from collections import Counter
import json
from pathlib import Path
import unittest

PATH = Path(__file__).with_name("results.json")
EXPECTED = {"unseen": (1, 1, 1), "admitted": (0, 1, 1),
            "consumed": (0, 0, 1), "done": (0, 0, 0)}


@unittest.skipUnless(PATH.exists(), "awaiting aggregate replay")
class Recount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(PATH.read_text())

    def verify_record(self, stage, item):
        self.assertEqual(item["phase"], stage)
        work = item["costs"]
        for side, needed in zip(("host", "reader", "sender"), EXPECTED[stage], strict=True):
            self.assertEqual(work[side]["transactions"], needed)
            for field in ("logical", "db_wchar", "db_syscw"):
                self.assertEqual(work[side][field] > 0, bool(needed))
        self.assertGreaterEqual(item["full_ns"], item["reply_ns"])

    def test_paired(self):
        rows = self.data["paired"]
        self.assertEqual(Counter((row["phase"], row["first"]) for row in rows),
                         Counter((stage, name) for stage in EXPECTED for name in ("local", "regular")))
        for row in rows:
            stage = row["phase"]
            for name in ("local", "regular"):
                item = row[name]
                self.verify_record(stage, item)
                self.assertEqual(item["initial"], 8-EXPECTED[stage][1])
                self.assertEqual(item["final"], 8)
                self.assertEqual(item["ready"], 78 if name == "regular" else 0)
                self.assertEqual(item["business"] > 0, name == "regular")
                self.assertEqual(item["shutdown"] > 0, name == "regular")
                for side in item["costs"]:
                    self.assertEqual(item["costs"][side]["logical"], row["local"]["costs"][side]["logical"])

    def test_restarts(self):
        wanted = {"before_host": "unseen", "after_host": "admitted", "before_reader": "admitted",
                  "after_reader": "consumed", "before_commit": "consumed", "after_commit": "done"}
        rows = self.data["interrupted"]
        self.assertEqual(Counter(row["fault"] for row in rows), Counter(wanted.keys()))
        for row in rows:
            stage = wanted[row["fault"]]
            self.assertEqual(row["phase"], stage)
            self.verify_record(stage, row["completion"])
            self.assertEqual(row["initial"], 8-EXPECTED[stage][1])
            self.assertEqual(row["final"], 8)
            self.assertTrue(row["withdrawal_refused"] and row["rejected_mismatch"])

    def test_confirmation_only(self):
        sample = self.data["confirmation_only"]
        self.assertEqual(set(sample), set(EXPECTED))
        for stage, row in sample.items():
            self.assertEqual(row["refused"], bool(EXPECTED[stage][1]))
            self.assertEqual(row["events"], 8-EXPECTED[stage][1])
