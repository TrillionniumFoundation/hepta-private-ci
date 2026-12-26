"""Independent small-grid checks and accounting identities."""
from fractions import Fraction
from itertools import product
import json
from math import log, sqrt
from pathlib import Path
import unittest

from . import accounting as a


class TestAccounting(unittest.TestCase):
    def test_reference_and_aggregates(self):
        report = a.accounting()
        self.assertEqual(report, json.loads(Path(__file__).with_name("results.json").read_text()))
        self.assertEqual(report["paired_runs"], 9)
        self.assertEqual(report["paired_full_difference_s"]["faster"], 2)
        for name, gain in report["observed_gains"].items():
            self.assertTrue(all(v > 0 for v in gain["source_means"]))
            self.assertAlmostEqual(gain["gain"] * 7178, gain["sum_gain"])
            self.assertTrue(gain["descriptive_95"][0] < gain["gain"] < gain["descriptive_95"][1])
            endpoint = 14 if name == "matched" else 18
            by_count = gain["omitted_dialogues_to_sum_bounds"]
            self.assertGreater(by_count[str(endpoint-1)][0], 0)
            self.assertLess(by_count[str(endpoint)][0], 0)

    def test_reject_double_count_and_broken_wire(self):
        out, clock = a.read("results.json"), a.read("timing.json")
        seed = next(iter(out["seeds"]))
        clock["seeds"][seed][0]["matched"]["clean"]["ns"] += 1
        with self.assertRaisesRegex(ValueError, "Adam replay"):
            a.resources(out, clock)
        out["seeds"][seed]["mixed"]["complete"]["labels"] += 1
        with self.assertRaisesRegex(ValueError, "wire"):
            a.resources(out, a.read("timing.json"))

    def test_raw_paired_cost_crossings(self):
        out, clock = a.read("results.json"), a.read("timing.json")
        counts, rows = a.resources(out, clock)
        # Evaluate each whole path first, including a nonzero per-byte price.
        for q, rate in product((0, 0.5, 1), (0, 0.01, 200)):
            curve = a.frontier(rows, counts, q, rate)
            tie = curve["tie_in_unit_interval"]
            if rate == 200 and q == 1:
                self.assertIsNone(tie)
                self.assertGreater(curve["slope"], 0)
            for p in [0, 0.25, 1] + ([] if tie is None else [tie]):
                total = 0
                for seed, entries in clock["seeds"].items():
                    for r in entries:
                        m, b = r["mixed"], r["matched"]
                        mixed = (m["complete"]["ns"] + p*(m["withdraw_ns"] + q*m["clean"]["ns"])) / 1e9
                        adam = (b["complete"]["ns"] + p*b["clean"]["ns"]) / 1e9
                        total += mixed - adam + p*rate*(1969 + (q-1)*9625284)/1e6
                self.assertAlmostEqual(total / 9, curve["intercept"] + p*curve["slope"])
                if p == tie:
                    self.assertAlmostEqual(total, 0)
        curves = a.accounting()["withdrawal_curves_by_audit_rate"]
        self.assertEqual([curves[k]["wall"]["lower_cost_at_end"] for k in ("0", "0.5", "1")], [9, 8, 5])
        self.assertEqual(curves["1"]["byte_slope"], 1969)
        self.assertEqual(curves["0"]["byte_slope"], -9623315)

    def test_subset_bounds_by_enumeration(self):
        # Every feasible pair of discretized marginal totals, permitting dependence.
        for n in range(1, 5):
            extrema = {}
            for v in product((0, 0.5, 1), repeat=2*n):
                control, candidate = v[:n], v[n:]
                for k in range(n + 1):
                    key = (n, k, sum(control), sum(candidate))
                    val = sum(control[:k]) - sum(candidate[:k])
                    low, high = extrema.get(key, (val, val))
                    extrema[key] = min(low, val), max(high, val)
            for key, bounds in extrema.items():
                self.assertEqual(a.subset_bounds(*key), bounds)

    def test_fixed_horizon_boundary(self):
        for d in (0.00189551, 0.05, 0.25):
            report = a.future_gate(d, 7178)
            n = report["groups_for_strict_positive_at_same_effect"]
            self.assertGreater(d, sqrt(2*log(40)/n))
            self.assertLessEqual(d, sqrt(2*log(40)/(n-1)))

    def test_cost_identity_and_counterexample(self):
        # Split at the decision discontinuity. On each side midpoint integration is exact.
        for j, y in product(range(21), (0, 1)):
            p = Fraction(j, 20)
            integral = p*a.action_cost(p, y, p/2) + (1-p)*a.action_cost(p, y, (1+p)/2)
            self.assertEqual(2*integral, (p-y)**2)
        rows = a.threshold_counterexample()
        self.assertLess(rows["candidate"]["brier"], rows["control"]["brier"])
        self.assertGreater(rows["candidate"]["fixed_half"], rows["control"]["fixed_half"])

    def test_ties_and_zero_exposure(self):
        fields = dict(delta=0.002, n=7000, pre=0.3, fixed=0.2, marginal=1e-5, adoption=0.5, price=0.05)
        result = a.economics(**fields)
        for key, name in (("price", "price"), ("adoption", "adoption"), ("n", "volume")):
            trial = fields | {key: result[name+"_tie"]}
            self.assertAlmostEqual(a.economics(**trial)["net"], 0)
        self.assertLess(a.economics(**(fields | {"n": int(result["volume_tie"])}))["net"], 0)
        self.assertGreater(a.economics(**(fields | {"n": int(result["volume_tie"])+1}))["net"], 0)
        for key in ("n", "adoption", "delta"):
            self.assertIsNone(a.economics(**(fields | {key: 0}))["price_tie"])
        self.assertEqual(a.economics(**(fields | {"adoption": 0}))["net"], -0.3)
        self.assertLess(a.economics(**(fields | {"pre": -1}))["price_tie"], 0)
        self.assertIsNone(a.economics(0, 1, 1, 0, 0, 1, 1)["adoption_tie"])
