"""Cross-check public aggregate statements without accessing the simulation archive."""
from pathlib import Path
import json
import unittest


class DeferResults(unittest.TestCase):
    def setUp(self):
        base = Path(__file__).parent
        self.doc = json.loads((base/"results.json").read_bytes())
        self.u = self.doc["utility"]
        self.rows = self.u["all"]
        self.audit = self.doc["usage"]["audit"]
        self.old = json.loads((base.parent/"whole"/"results.json").read_bytes())["utility"]["all"]

    def test_ledger(self):
        self.assertEqual(len(self.rows), 24)
        cost = self.u["prefix"]["count"]
        self.assertEqual(cost, self.audit["initial"])
        for scope, n in (("all", 102), ("no_conflict", 101)):
            subtotal = self.u[scope]["L.N"]["history_cents"]
            for row in self.u[scope].values():
                self.assertEqual((row["n"], row["target"]), (n, n-41))
                self.assertEqual(row["ok"]+row["wrong"]+row["empty"], n)
                self.assertEqual(row["arrived"]-row["restricted"], row["usable"])
                self.assertEqual(row["missed"]+row["usable"], row["waits"])
                self.assertLessEqual(row["arrived"], row["waits"])
                self.assertLessEqual(row["with_old_query"], row["arrived"])
                fees = row["orders"]+row["products"]+row["waits"]+2*row["missed"]
                fees += row["gap"].get("count", 0)
                self.assertEqual(row["cents"], 100*(row["ok"]-row["wrong"])-fees)
                self.assertEqual(row["history_cents"], row["cents"]+subtotal)
                self.assertAlmostEqual(row["cents"]/n/100, row["score"])

    def test_fixed_policy(self):
        for tag, row in self.rows.items():
            mode, policy = tag.split(".")
            if mode == "L":
                for k in ("orders", "products", "waits", "read_cases"):
                    self.assertEqual(row[k], self.old[policy]["queries" if k == "read_cases" else k])
            if mode == "W":
                prior = self.rows["L."+policy]
                self.assertEqual(self.u["changes"]["lost."+policy], 0)
                self.assertEqual((row["ok"], row["wrong"]), (prior["ok"], prior["wrong"]))
                self.assertLessEqual(row["orders"], prior["orders"])
                self.assertLessEqual(row["products"], prior["products"])
                self.assertGreaterEqual(row["waits"], prior["waits"])

    def test_prices(self):
        for name, data in self.u["comparisons"].items():
            left, right = name.split("-")
            a = self.rows[left]
            b = self.rows[right+left[1:]]
            self.assertEqual(data["delta_cents"], a["cents"]-b["cents"])
            self.assertEqual(data["delta_calls"], a["gap"].get("count", 0)-b["gap"].get("count", 0))
            self.assertEqual(data["before_old_charge"]-data["delta_calls"], data["delta_cents"])

    def test_approval_and_audit(self):
        self.assertEqual(self.doc["approvals"], dict(active_end=0, denied_after_wait=1))
        self.assertEqual(self.audit["identical"], 102*8)
        self.assertEqual(self.audit["paths"], 102*24)
        for metric in ("waits", "orders", "products"):
            self.assertEqual(self.audit[metric], sum(r[metric] for r in self.rows.values()))
        self.assertEqual(self.audit["original"], sum(r["gap"].get("count", 0) for r in self.rows.values()))
        self.assertEqual(self.audit["reranked"], sum(v for k, v in self.u["changes"].items()
                                                    if k.startswith("revised.")))

    def test_posthoc_bound(self):
        gross_remaining = {}
        for key, item in self.rows.items():
            self.assertEqual(item["with_old_query"], item["arrived"])
            self.assertEqual(item["approved_old_query"], item["usable"])
            value = item["cents"]+item["orders"]+item["products"]
            if key[2:] != "N":
                self.assertLess(value, 0)
            free = value+item["gap"].get("count", 0)
            if free > 0:
                gross_remaining[key] = free
        self.assertEqual(gross_remaining, {"W.U11": 16, "L.U11": 19})
        for suffix in ("J", "C", "G", "U11", "R11", "P11", "S21"):
            self.assertEqual(self.u["comparisons"]["W."+suffix+"-L"]["delta_calls"], 0)
            self.assertEqual(self.u["comparisons"]["A."+suffix+"-W"]["up"], 0)
