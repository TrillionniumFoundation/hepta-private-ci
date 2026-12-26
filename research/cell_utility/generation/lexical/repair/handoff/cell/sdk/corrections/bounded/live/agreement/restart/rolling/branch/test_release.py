"""Verify denominators and account for every budget component, including unsuccessful retries."""
from collections import Counter
import json
import unittest

from .timing import DIRECT, PHASES, ROUTES
from .summary import HERE, summary, ledger


@unittest.skipUnless((HERE/"results.json").exists(), "replay not released")
class Accounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads((HERE/"results.json").read_text())

    def test_all_schedules(self):
        raw = self.raw
        schedules = {"warm": (1, 4, 250), "reader_exit": (1, 4, 250), "cold": (250, 650, 1250)}
        expected = [(arm, ms, k) for k in range(6) for arm, options in schedules.items() for ms in options]
        self.assertEqual(Counter((r["arm"], r["first_ms"], r["repeat"]) for r in raw["rows"]), Counter(expected))
        self.assertEqual((raw["ceiling"], raw["reserve"]), (1_500_000_000, 150_000_000))
        self.assertGreaterEqual(raw["wall_ns"], sum(r["wall_ns"] for r in raw["rows"]))

    def test_each_attempt(self):
        raw = self.raw
        for row in raw["rows"]:
            self.assertEqual(row["first_ns"], row["overhead_ns"]-row["first_audit_ns"]-row["first_cleanup_ns"])
            available = max(0, raw["ceiling"]-raw["reserve"]-row["overhead_ns"])
            self.assertEqual(available, row["available_ns"])
            self.assertEqual(row["eligible"], bool(available) and not row["first"]["reply_seen"]
                             and not row["first"]["old_alive"])
            self.assertEqual(row["events"], 7+int(row["stage"] in DIRECT))
            for route in ROUTES:
                receipt = ledger(row, route)
                self.assertLessEqual(receipt["all_in"], row["wall_ns"])
                self.assertGreaterEqual(receipt["all_in"], receipt["stopped"])
                self.assertGreaterEqual(receipt["stopped"], receipt["elapsed"])
                self.assertEqual(receipt["timely"], receipt["seen"] and receipt["elapsed"] <= raw["ceiling"])
                self.assertEqual(receipt["events"], 7+int(receipt["last"] in DIRECT))
                self.assertGreaterEqual(PHASES.index(receipt["last"]), PHASES.index(row["stage"]))
                if not row["eligible"]:
                    self.assertNotIn(route, row)
                    continue
                item = row[route]
                self.assertEqual(item["total_ns"], row["overhead_ns"]+item["elapsed_ns"])
                self.assertEqual(item["stop_ns"], item["total_ns"]+item["close_ns"])
                self.assertEqual(item["late_ns"], max(0, item["elapsed_ns"]-available))
                self.assertGreaterEqual(item["observed_bytes"], item["ready_bytes"])
                if route == "split" and row["stage"] in DIRECT:
                    self.assertEqual(item["mode"], "direct")
                    self.assertFalse(item["started"] or item["sent"] or item["observed_bytes"])
                    self.assertEqual(item["events"], row["events"])
                else:
                    self.assertEqual(item["mode"], "restart")
                if item["seen"]:
                    self.assertEqual(item["last"], "done")

    def test_paired_identity(self):
        views = summary(self.raw)["metrics"]
        for data in views.values():
            diff = data["split"]["timely"]-data["regular"]["timely"]
            self.assertEqual(diff, data["paired"]["split"]-data["paired"]["regular"])
        for route in ROUTES:
            for key in ("started", "sent", "wire", "workers", "shutdown"):
                self.assertEqual(views["all"][route][key],
                                 views["direct"][route][key]+views["fallback"][route][key])
