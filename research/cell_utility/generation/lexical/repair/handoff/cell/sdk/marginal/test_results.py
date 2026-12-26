"""Independent arithmetic from panel summaries. No raw records or SDK needed."""
import json
from fractions import Fraction
from pathlib import Path
import unittest
from .protocol import ARMS, CLOSE, N, PANELS


class Totals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        here = Path(__file__).resolve().parent
        cls.study = json.loads((here/"results.json").read_text())
        cls.teaching = json.loads((here/"lock.json").read_text())["training"]

    def test_totals(self):
        self.assertEqual(sum(t["services"]["tasks"] for t in self.teaching.values()), 82)
        self.assertEqual(sum(t["services"]["requests"] for t in self.teaching.values()), 733)
        sent, received = 0, 1
        for group in self.study["panels"].values():
            arms = group["arms"]
            self.assertEqual(set(arms), set(ARMS))
            for name, x in arms.items():
                self.assertEqual(x["tasks"], N)
                self.assertEqual(x["approved"], x["entered"])
                self.assertEqual(x["approved"], N+x["writes"]+x["checks"])
                self.assertEqual(x["denied"], N*int(name == "deny"))
                self.assertEqual(x["approved"]+x["denied"], x["interruptions"])
                self.assertEqual(x["model_calls"], N+x["interruptions"])
                self.assertEqual(x["questions"], 7*N)
                self.assertEqual(x["requests"], x["questions"]+x["writes"]+x["checks"])
                self.assertEqual(x["passed"], x["repaired"])
                self.assertEqual(x["passed"], x["available"])
                self.assertEqual(x["passed"], x["official"])
                self.assertEqual(x["passed"], x["completed"])
                self.assertEqual(x["already_available"], 0)
                self.assertEqual(x["spent_unfinished"], 7*(N-x["passed"]))
                self.assertEqual(x["no_consensus"]+x["denied"]+x["completed"], N)
                self.assertEqual(x["wrong_order"]+x["drift"]+x["assertion_failed"], 0)
                sent += N*(2+CLOSE.size)+x["writes"]+x["checks"]
                received += 4*N+x["writes"]+x["checks"]
        self.assertEqual(self.study["pipe"]["sdk_sent"], sent)
        self.assertEqual(self.study["pipe"]["sdk_received"], received)
        for name, traffic in self.study["native"].items():
            n = len(PANELS)*N*int(name not in ("H", "deny"))
            self.assertEqual(traffic, dict(processes=n, sent=69*n, received=5*n, total=74*n))

    def test_pairs(self):
        for group in self.study["panels"].values():
            joint = group["arms"]["LAB"]
            for ref, row in group["pairs"].items():
                control = group["arms"][ref]
                net = joint["passed"]-control["passed"]
                self.assertEqual(net, row["all_delta"])
                self.assertEqual(net, row["visible_delta"])
                self.assertEqual(net, row["gain"]-row["loss"])
                self.assertEqual(row["both"]+row["gain"], joint["passed"])
                self.assertEqual(row["both"]+row["loss"], control["passed"])
                self.assertEqual(row["both"]+row["loss"]+row["gain"]+row["neither"], N)
                d = joint["requests"]-control["requests"]
                self.assertEqual(d, row["delta_requests"])
                self.assertEqual(row["both_request_delta"], 0)
                self.assertEqual(row["neither_request_delta"], 0)
                self.assertEqual(d, row["extra_on_gains"]+row["extra_on_losses"])
                self.assertEqual(row["value_equal"], str(Fraction(d, net)) if net else None)
                self.assertLessEqual(row["paired_pass_only_low"], net)
                self.assertGreaterEqual(row["paired_pass_only_high"], net)
                self.assertEqual(row["selected_operated_delta"], row["gain"])
            c, p = group["credit"], group["patterns"]
            self.assertEqual(sum(p.values()), N)
            self.assertEqual(c["net"], group["pairs"]["L"]["all_delta"])
            self.assertEqual(c["twice_A"]+c["twice_B"], 2*c["net"])
            self.assertEqual(c["standalone_sum"]+c["last_sum"], 2*c["net"])
            self.assertEqual(p.get("nonmonotone", 0), 0)
            self.assertEqual(c["net"], N-p.get("no_increment", 0))

    def test_same_pair(self):
        for name, row in self.study["preference"].items():
            self.assertEqual(row["off_only"]+row["on_only"], 0)
            self.assertEqual(row["both"]+row["neither"], N)
            self.assertEqual(row["off_extra_requests"], row["both"])
            self.assertEqual(row["both"], self.study["panels"]["on"]["arms"][name]["passed"])

    def test_exploratory_cost_envelope(self):
        # Added after panel scoring. Exact line intersections require no new inputs.
        for key in ("on", "off"):
            arms = self.study["panels"][key]["arms"]
            eligible = [k for k in ARMS if k != "deny"]
            def crossing(low, high):
                return Fraction(arms[high]["requests"]-arms[low]["requests"],
                                arms[high]["passed"]-arms[low]["passed"])
            def value(k, price):
                return price*arms[k]["passed"]-arms[k]["requests"]
            extra = int(key == "off")
            self.assertEqual(crossing("L", "LA"), Fraction(529, 64)+extra)
            self.assertEqual(crossing("LA", "H"), Fraction(727, 83)+extra)
            self.assertGreater(crossing("LA", "LAB"), crossing("LAB", "H"))
            first, last = crossing("L", "LA"), crossing("LA", "H")
            for price, winners in ((0, {"L"}), (first, {"L", "LA"}), (last, {"LA", "H"})):
                best = max(value(k, price) for k in eligible)
                self.assertEqual({k for k in eligible if value(k, price) == best}, winners)
            self.assertEqual(value("H", last)-value("LAB", last), Fraction(110, 83))
            self.assertEqual(max(eligible, key=lambda k: arms[k]["passed"]), "H")
