"""Risk-before-log aggregation, shared source resampling and failure mass."""

import math
import unittest

from .online_portfolio_analysis_v4 import analyze_online
from .online_portfolio_policy_v4 import ARMS
from .online_portfolio_study_v4 import OnlinePlanV4


def population(plan):
    rows = []
    for case in plan.cases():
        value = .2 * case.source_id + .01 * ARMS.index(case.arm)
        rows.append({"case_id": case.case_id, "case": case.declaration(), "failure": None,
            "full_invocation_return": value, "net_with_audit_close": value + .001,
            "net_return": value + .002, "service_only_return": value + .003, "observed_utility": value + .01,
            "full_invocation_cost": .01, "service_cost": .007, "invocation_cpu_seconds": .02,
            "invocation_wall_seconds": .03, "query_cpu_seconds": .001, "query_wall_seconds": .002,
            "query_count": int(case.arm not in {"stop0", "global_fixed"}),
            "artifact_sha256": {key: "a" * 64 for key in ("image", "audio", "video", "text")}})
    return rows


class OnlineAnalysisTests(unittest.TestCase):
    def test_CE_averages_risk_not_source_CE_and_source_pairing_preserves_offsets(self):
        plan = OnlinePlanV4(integration=True)
        result = analyze_online(population(plan), plan)
        expected_stop = -.5 * math.log((1 + math.exp(-.4)) / 2)
        self.assertNotAlmostEqual(expected_stop, .1)
        for model in result["models"].values():
            self.assertAlmostEqual(model["policies"]["stop0"]["CE"]["full_invocation_return"], expected_stop)
            key = "paid_prefix_innovation_q5_minus_initial_public_q41"
            self.assertAlmostEqual(model["contrasts"][key]["CE_difference"], .02)
            for boundary in model["contrasts"][key]["nominal_source_bootstrap_CI95"]:
                self.assertAlmostEqual(boundary, .02)

    def test_failed_query_remains_in_full_arm_denominator_and_moment(self):
        plan = OnlinePlanV4(integration=True); rows = population(plan)
        row = next(r for r in rows if r["case"]["arm"] == "paid_prefix_innovation_q5")
        row["failure"] = "fixture_query_failure"; row["artifact_sha256"] = {}
        row["full_invocation_return"] = -1.2
        result = analyze_online(rows, plan)
        name = row["case"]["ancestor"]
        selected = [r for r in rows if r["case"]["ancestor"] == name and r["case"]["arm"] == "paid_prefix_innovation_q5"]
        expected = -.5 * math.log(sum(math.exp(-2 * r["full_invocation_return"]) for r in selected) / 8)
        summary = result["models"][name]["policies"]["paid_prefix_innovation_q5"]
        self.assertEqual(summary["request_count"], 8)
        self.assertEqual(summary["failure_count"], 1)
        self.assertAlmostEqual(summary["CE"]["full_invocation_return"], expected)
        self.assertEqual(result["actual_requests"], 160)
        self.assertEqual(result["actual_media_files"], 636)

    def test_missing_duplicate_or_reordered_online_rows_cannot_change_the_population(self):
        plan = OnlinePlanV4(integration=True); rows = population(plan)
        for changed in (rows[:-1], rows + [rows[0]], rows[::-1]):
            with self.assertRaises(ValueError):
                analyze_online(changed, plan)


if __name__ == "__main__":
    unittest.main()
