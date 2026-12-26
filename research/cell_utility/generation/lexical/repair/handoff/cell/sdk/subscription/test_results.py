"""Check paired costs, rejections, exact message sizes and fallback arithmetic."""
from fractions import Fraction
from pathlib import Path
import json
import unittest

from ..marginal.protocol import CLOSE
from .economics import summary
from .policy import ARMS, N, R, RATIOS, donors

HERE = Path(__file__).resolve().parent


class CheckResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_text())
        cls.lock = json.loads((HERE/"lock.json").read_text())

    def test_teaching(self):
        self.assertEqual(sum(x["tasks"] for x in self.lock["service"].values()), 161)
        audit = self.lock["independent_check"]
        self.assertEqual(audit["tasks"], 40)
        self.assertEqual(audit["wrong_actions"]+audit["drift"], 0)
        self.assertEqual(self.lock["probes"]["copies"], self.lock["probes"]["probes"])
        for k, data in self.lock["schedules"].items():
            self.assertEqual(sum(data.values()), R)
            if k == "1":
                cost = sum(donors(name)*n for name, n in data.items())
                self.assertEqual(21*cost, self.lock["bytes"]["selected_donors"])
        b = self.lock["bytes"]
        self.assertEqual(b["controls"]+b["local"]+b["selected_donors"], 4*R*21)

    def test_cases(self):
        totals = self.data["totals"]
        self.assertEqual(self.data["checks"]["cases"], 2*N)
        self.assertEqual(self.data["checks"]["refresh_changed"], 0)
        sent, received = 0, 1
        for panel, arms in totals.items():
            self.assertEqual(set(ARMS), set(arms))
            for key, row in arms.items():
                who = self.data["roles"][panel][key]
                self.assertEqual(row["tasks"], N)
                self.assertEqual(row["approved"], N+row["writes"]+row["checks"])
                self.assertEqual(row["approved"], row["entered"])
                self.assertEqual(row["approved"]+row["denied"], row["interruptions"])
                self.assertEqual(row["model_calls"], row["interruptions"]+N)
                self.assertEqual(row["requests"], 7*N+row["checks"]+row["writes"])
                self.assertEqual(row["passed"], row["completed"])
                self.assertEqual(row["passed"], row["repaired"])
                self.assertEqual(row["denied"], N*int(key == "deny"))
                self.assertEqual(row["denied"]+row["passed"]+row["no_consensus"], N)
                self.assertEqual(row["spent_unfinished"], 7*(N-row["passed"]))
                self.assertEqual(row["drift"]+row["wrong_order"]+row["assertion_failed"], 0)
                self.assertEqual(who["student"]+who["teacher"], row["passed"])
                self.assertEqual(who["student"]+who["unresolved"], who["inferences"])
                self.assertEqual(who["unresolved"], who["fallback"]+row["no_consensus"])
                if key not in ("deny", "old_L", "old_LA"):
                    self.assertEqual(row["passed"], N)
                if key not in ("deny", "choose"):
                    pair = self.data["pairs"][panel][key]
                    self.assertEqual(pair["both"], row["passed"])
                    self.assertEqual(pair["both_delta"], -row["passed"]*int(key.startswith("old_")))
                self.assertEqual(totals["off"][key]["requests"]-totals["on"][key]["requests"],
                                 row["passed"])
                sent += N*(2+CLOSE.size)+row["writes"]+row["checks"]
                received += 4*N+row["writes"]+row["checks"]
        self.assertEqual(sent, self.data["pipe"]["sent"])
        self.assertEqual(received, self.data["pipe"]["received"])
        for key, wire in self.data["native"].items():
            n = 2*N*int(key not in ("deny", "H", "old_H"))
            self.assertEqual(wire, dict(processes=n, sent=69*n, received=5*n, total=74*n))

    def test_expenses(self):
        self.assertEqual(summary(self.data), json.loads((HERE/"derived.json").read_text()))
        for panel, fees in self.data["alternate"].items():
            self.assertEqual(set(fees), set(RATIOS))
            for price, entry in fees.items():
                self.assertEqual(entry["completed"], N)
                self.assertEqual(entry["requests"], self.data["totals"][panel]["H"]["requests"])
                self.assertEqual(Fraction(entry["surcharge"]),
                                 entry["subscriptions"]*Fraction(price)+entry["teacher"])
            for k in ("subscriptions", "teacher"):
                self.assertEqual(fees["1"][k], self.data["roles"][panel]["choose"][k])

    def test_continuum(self):
        # New analysis of frozen prices, with equality assigned to fewer donors.
        from .policy import choose
        cuts = sorted({Fraction(q, n) for q in (2, 3) for n in (1, 2)})
        grid = [Fraction(0)]+cuts
        for flags in range(16):
            for q in (2, 3):
                for x, y in zip(grid, cuts+[Fraction(100)]):
                    self.assertEqual(choose(flags, q, x), choose(flags, q, (x+y)/2))
        for panel, fees in self.data["alternate"].items():
            lines = [(fees[str(x)]["teacher"], fees[str(x)]["subscriptions"]) for x in grid]
            self.assertEqual(lines, [(17, 36), (30, 22), (44, 12), (53, 7), (71, 0)])
            roles = self.data["roles"][panel]
            self.assertGreater(min(a for a, _ in lines), roles["M"]["teacher"])
            self.assertEqual(roles["M"]["subscriptions"], 0)
            # Solve a+b*x < h+d*x simultaneously for all fixed four-local policies.
            intervals = []
            for lo, hi, (a, b) in zip(grid, cuts+[None], lines):
                for k in ("H", "L", "LA", "LB", "LAB"):
                    h, d = roles[k]["teacher"], roles[k]["subscriptions"]
                    if b == d:
                        if a >= h:
                            hi = lo
                            break
                        continue
                    cross = Fraction(h-a, b-d)
                    if b < d:
                        lo = max(lo, cross)
                    else:
                        hi = min(hi, cross) if hi is not None else cross
                if hi is None or lo < hi:
                    intervals.append((lo, hi))
            self.assertEqual(intervals, [(Fraction(3, 14), 1), (1, Fraction(3, 2)),
                                         (Fraction(3, 2), 2), (2, Fraction(18, 7))])
            for x in cuts[:-1]:
                a, b = lines[grid.index(x)]
                fixed = [roles[k]["teacher"]+roles[k]["subscriptions"]*x
                         for k in ("H", "L", "LA", "LB", "LAB")]
                self.assertLess(a+b*x, min(fixed))
