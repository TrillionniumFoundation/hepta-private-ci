import unittest

from .protocol import MODES
from .report import read
from .run import lock


class SocketResults(unittest.TestCase):
    def test_evidence(self):
        r = read("results")
        self.assertEqual(r["source"], lock())
        self.assertEqual(r["source"], read("source"))
        self.assertEqual({v["selected"] for v in r["modes"].values()}, {4608})
        self.assertEqual({v["scans"] for v in r["modes"].values()}, {60817})
        self.assertEqual(r["verified_cheap"], 3278)
        self.assertEqual(r["verified_feasible"], 3287)
        self.assertEqual(len({v["reference"] for v in r["modes"].values()}), 1)
        self.assertEqual(r["interruption"]["wrong"]["confirmed"], 0)
        self.assertEqual(r["interruption"]["missing"]["applied"], 1)

    def test_wire(self):
        r = read("results")["modes"]
        self.assertEqual(r["original"]["wire"], 896204)
        self.assertEqual(r["short"]["wire"], 243020)
        self.assertTrue(43400 <= r["delta"]["wire"] <= 50268)
        for mode, status in r.items():
            self.assertEqual(len(status["ledger"]), 7)
            total = 0
            for link in status["ledger"]:
                for a, b in (("peer", "root"), ("root", "peer")):
                    data = link[a]
                    self.assertEqual(data["sent"], link[b]["received"])
                    self.assertEqual(data["proposed"], data["confirmed"])
                    self.assertEqual(data["confirmed"], link[b]["applied"])
                    self.assertEqual(sum(data[k] for k in ("headers", "receipts", "bodies")), data["sent"])
                    total += data["sent"]
            self.assertEqual(total, status["wire"])

    def test_clocks(self):
        for index, name in enumerate(("time", "time_repeat")):
            run = read(name)
            self.assertEqual(run["reverse"], index)
            for k in MODES:
                row = run["modes"][k]
                self.assertEqual(len(row["workers"]), 8)
                self.assertGreater(row["summary"]["closed"][0], row["steady_ns"])
                self.assertEqual(len(row["summary"]["telemetry_payloads"]), 7)
                self.assertGreater(row["measured_cpu"], 0)
                self.assertGreaterEqual(row["coordinator_round_ns"]["p95"], row["coordinator_round_ns"]["p50"])
