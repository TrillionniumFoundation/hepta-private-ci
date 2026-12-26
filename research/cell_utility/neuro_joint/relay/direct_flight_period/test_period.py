from types import SimpleNamespace
import unittest

from ..direct_flight_stream.state import DAYS
from .policy import CONTROLS, ORDER, available, decide, recheck, summary
from .rollout import verified


class TestPeriod(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(available(6, "delayed"), [4])
        self.assertEqual(available(7, "delayed"), [5])
        self.assertEqual(available(5, "delayed"), [2, 3])
        self.assertEqual(available(5, "missing"), [0, 1, 3, 4])
        self.assertEqual(available(5, "previous"), [4])
        self.assertEqual(available(5, "stale"), [])
        self.assertEqual(summary("missing")["dropped"], 4)
        self.assertEqual(summary("stale")["expired_on_arrival"], 10)

    def test_own(self):
        live = [{k: k} for k in ORDER]
        self.assertEqual(decide("own", "live", []), 8)
        self.assertEqual(decide("own", "live", live[:-1]), 48)
        self.assertEqual(decide("own", "live", live), 48)
        self.assertEqual(decide("own", "delayed", live[:1]), 8)
        with self.assertRaises(ValueError):
            decide("own", "live", [dict(live[0] | live[1])])

    def test_reconstruction(self):
        for name, (family, rule) in CONTROLS.items():
            decisions, signals = [], []
            for j in range(len(DAYS)):
                k = decide(family, rule, signals)
                decisions.append(k)
                signals.append({k: 48-j} if family == "own" else {p: j*p for p in ORDER})
            recheck(name, decisions, signals)
            if rule == "stale":
                self.assertEqual(decisions, [8]*12)
            with self.assertRaises(ValueError):
                recheck(name, [1]+decisions[1:], signals)

    def test_unknowns(self):
        reports = {k: SimpleNamespace(actions=bytes(384), receipts=[SimpleNamespace(price=100, scans=1)]*384,
                                     wire=70) for k in ORDER}
        reports[8].actions = bytes([1])+bytes(383)
        reports[8].receipts[0] = SimpleNamespace(price=80, scans=3)
        gains, calls, scans, unknown = verified(reports, 8)
        self.assertEqual((calls, scans, unknown), (1, 1, 383))
        self.assertEqual(gains[8], 10000)
        self.assertEqual(gains[1], 0)
        self.assertEqual(verified(reports, 1)[2], 3)
