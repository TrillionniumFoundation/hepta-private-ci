from collections import Counter
import json
from pathlib import Path
import unittest

from .audit import prices
from .panel import TEACHERS


BASE = Path(__file__).parent


class LiveReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outcomes = json.loads((BASE/"results.json").read_text())
        cls.audit = json.loads((BASE/"audit.json").read_text())

    def test_matched(self):
        for item in self.outcomes["domains"].values():
            self.assertEqual(item["source"]["x"], 4)
            for name, row in item["arms"].items():
                train = row["training"]
                n = 36 if name == "pool" else 12 if name in (*TEACHERS, "equal", "blend") else 0
                self.assertEqual(train.get("windows", 0), n)
                self.assertEqual(train.get("decisions", 0), 2*n)
                self.assertEqual(row["sender"].get("Learn_processes", 0), n)
                for side in ("sender", "receiver"):
                    self.assertEqual(row[side].get("Score_processes", 0), int(n > 0))
            info = item["source"]["summary"]
            for metric in ("trials", "decisions", "windows"):
                column = "tasks" if metric == "trials" else metric
                self.assertEqual(item["sdk"][metric], sum(v["service"][column] for v in info.values()))

    def test_wire_costs(self):
        for item in self.outcomes["domains"].values():
            for name, row in item["arms"].items():
                ipc = row["ipc"]
                totals = row["groups"]["all"]
                n = totals["trials"]
                self.assertEqual(totals["receipts"], 7*n)
                self.assertEqual(totals["sent"], totals["payload"]+11*n)
                for msg in ("serve", "repeat", "audit"):
                    self.assertEqual(ipc[msg]["n"], n)
                for msg in ("attach", "retired", "denied"):
                    self.assertEqual(ipc[msg]["n"], 1)
                registration = ipc["attach"]["sent"]+ipc["attach"]["received"]
                app = registration+totals["payload"]+18*n
                native = sum(v for side in ("sender", "receiver")
                             for k, v in row[side].items() if k.endswith(("_in", "_out")))
                self.assertEqual(row["application_B"], app)
                self.assertEqual(row["with_native_B"], app+native)
                total = sum(v["sent"]+v["received"] for v in ipc.values())+native
                self.assertEqual(row["full_B"], total)

    def test_aggregate(self):
        for k, row in prices(self.outcomes).items():
            self.assertEqual(self.audit[k], row)
        self.assertEqual(self.audit["common"]["trials"], 165)
        self.assertEqual(self.audit["common"]["decisions"], 1933)
        for dom, info in self.audit["details"].items():
            self.assertEqual(sum(r["parallel"] for r in info.values()), info["gpt"]["parallel"])
            for name, row in self.outcomes["domains"][dom]["arms"].items():
                summary = row["groups"]["all"]
                for keys in (("first","switch","later"), ("rotation0","rotation1","rotation2")):
                    measures = Counter()
                    for tag in keys:
                        measures.update(row["groups"][tag])
                    for field in ("payload","wrong","decisions","trials","brier_numerator"):
                        self.assertEqual(summary.get(field, 0), measures[field])
                for field in ("payload", "wrong"):
                    self.assertEqual(sum(r.get(name+"_"+field, 0) for r in info.values()),
                                     summary.get(field, 0))

    def test_baseline_floor(self):
        arms = self.audit["measures"]
        blend = arms["blend"]
        lower = blend["attach_B"]+18*blend["trials"]
        single = min(arms[k]["application_B"] for k in TEACHERS)
        local = min(arms[k]["application_B"] for k in ("all","four","packed","fixed"))
        self.assertGreater(lower, max(single, local))
        self.assertEqual((lower-single, lower-local), (61, 139))
        self.assertEqual(arms["equal"]["wrong"]-blend["wrong"], 44)
        self.assertEqual(blend["wrong"], arms["four"]["wrong"])
