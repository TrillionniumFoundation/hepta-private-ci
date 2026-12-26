import unittest

from ..direct_flight.simulator import digest
from .policy import ORDER
from .report import read
from .run import lock


class PeriodResults(unittest.TestCase):
    def test_expiry(self):
        result = read("selection")
        self.assertEqual(result["source"], lock())
        r = result["observed"]
        self.assertEqual(len(r["policies"]), 17)
        self.assertEqual(r["histories"]["stale"]["cold"], 12)
        self.assertEqual(r["histories"]["delayed"]["cold"], 2)
        for panel in r["policies"]:
            rows = {k: dict(zip(r["columns"], v, strict=True)) for k, v in panel.items()}
            self.assertEqual(rows["own_live"]["periods"][:8], list(ORDER))
            for name, row in rows.items():
                self.assertEqual(row["wire"]+row["control"]+row["telemetry"], row["all_bytes"])
                self.assertEqual(row["extra"]+4860, row["calls"])
                if name.startswith("own_"):
                    self.assertEqual(row["extra"], 0)
                    self.assertEqual(row["telemetry"], 504)
                if name.endswith("stale"):
                    self.assertEqual(row["periods"], [8]*12)
                    self.assertEqual(row["wire"], rows["k8"]["wire"])
                    self.assertEqual(row["feasible"], rows["k8"]["feasible"])
                if name.startswith("verified_"):
                    self.assertGreaterEqual(row["telemetry"], 12*(35+48*7*5))
                    self.assertGreaterEqual(row["oracle_gap"], row["external_gap"])

    def test_comparison(self):
        selected = read("selection")
        results = read("results")
        self.assertEqual(selected["source"], results["source"])
        self.assertEqual(results["selection"], digest(selected))
        self.assertEqual(results["physical"]["calls"], 9468)
        cols = results["report"]["columns"]
        for observed, exact in zip(selected["observed"]["policies"], results["report"]["assignments"], strict=True):
            for name, raw in exact.items():
                item = dict(zip(cols, raw, strict=True))
                paid = dict(zip(selected["observed"]["columns"], observed[name], strict=True))
                self.assertEqual(item["net"], item["cheap"]*10000-paid["calls"]*1000-paid["all_bytes"])
                self.assertEqual(item["relative_private"], item["net"]-exact["private"][1])
                self.assertGreaterEqual(item["harm_private"], item["loss_private"])
            self.assertEqual(exact["k8"][0], exact["verified_stale"][0])
            self.assertEqual(exact["k8"][0], exact["own_stale"][0])
