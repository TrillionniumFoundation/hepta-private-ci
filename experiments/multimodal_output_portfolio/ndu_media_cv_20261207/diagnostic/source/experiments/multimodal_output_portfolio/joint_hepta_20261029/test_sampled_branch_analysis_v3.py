"""Retained failures and risk-moment/source grouping, independent of Torch."""

import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

from .sampled_branch_analysis_v3 import PRIMARY, analyze_calibration, branch_arrays, select_global_static
from .sampled_branch_predictor_v3 import fit_public_ridge, save_head
from .sampled_branch_study_v3 import StudyPlan


def fixture_row(case, value=.8):
    return {"case": case.declaration(), "case_id": case.case_id, "prefix_state_sha256": "a" * 64,
            "failure": None, PRIMARY: value, "net_with_audit_close": value + .001,
            "net_return": value + .002, "service_only_return": value + .003,
            "observed_utility": value + .013, "service_cost": .01,
            "invocation_cpu_seconds": .01, "invocation_wall_seconds": .01,
            "full_invocation_cost": .013}


class BranchAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.plan = StudyPlan((("fixture", "a" * 64),), True)

    def test_late_failure_retained_in_exact_conditional_risk_population(self):
        cases = list(self.plan.training_branches()); rows = [fixture_row(case) for case in cases]
        row = rows[0]; row["failure"] = "after_readback"; row[PRIMARY] = -1.02
        features = {c.prefix_key: {view: np.array([math.sin(c.source_id + 1), .2], dtype=np.float64)
                                  for view in ("innovation", "input_history")} for c in cases}
        data = branch_arrays(rows, features, self.plan, "fixture", role="TRAIN")
        c = row["case"]; values = data["arrays"][PRIMARY][c["source_id"], 0, :, c["choice"]]
        self.assertEqual(len(values), 2)
        self.assertAlmostEqual(float(np.exp(-2 * values).mean()), (math.exp(2.04) + math.exp(-1.6)) / 2)
        self.assertTrue(data["public_complete"])
        self.assertEqual(data["late_and_early_failures_retained"], 1)

    def test_early_failure_does_not_borrow_sibling_state_or_drop_a_cell(self):
        cases = list(self.plan.training_branches()); rows = [fixture_row(case) for case in cases]
        features = {c.prefix_key: {view: np.ones(2, dtype=np.float64)
                                  for view in ("innovation", "input_history")} for c in cases}
        rows[0].update(prefix_state_sha256=None, failure="before_prefix")
        data = branch_arrays(rows, features, self.plan, "fixture", role="TRAIN")
        self.assertFalse(data["public_complete"])
        self.assertEqual(data["arrays"][PRIMARY].size, 40)
        self.assertEqual(data["features"], {})
        for invalid in (rows[1:], rows + [rows[0]]):
            with self.assertRaises(ValueError):
                branch_arrays(invalid, features, self.plan, "fixture", role="TRAIN")

    def test_static_selection_keeps_failed_best_candidate_and_changes_choice(self):
        rows = [fixture_row(case, .7 - .001 * case.choice) for case in self.plan.static_selection()]
        before = select_global_static(rows, self.plan)
        self.assertEqual(before["choices"]["fixture"], 0)
        row = next(row for row in rows if row["case"]["choice"] == 0)
        row.update(failure="delivery_failed", full_invocation_return=-2.)
        after = select_global_static(rows, self.plan)
        self.assertEqual(after["choices"]["fixture"], 1)
        self.assertEqual(after["statistics"]["fixture"]["selection_rows"], 328)
        self.assertEqual(after["statistics"]["fixture"]["failures_retained"], 1)

    def test_CAL_uses_mean_source_risk_moments_then_log_and_keeps_unavailable_views(self):
        rows = []
        for case in self.plan.calibration({"fixture": 0}):
            value = (.9 if case.source_id == 0 else .3) if case.phase == "CAL_STRONG_FIXED" else .5
            row = fixture_row(case, value)
            if case.conditional:
                row.update(prefix_state_sha256=None, failure="prefix_failed")
            rows.append(row)
        frozen = {"predictors": {"conditional_fixed_suffix": {"fixture": 0}},
                  "global_static": {"choices": {"fixture": 0}}}
        result = analyze_calibration(rows, {}, self.plan, frozen, "/unused", bootstrap=32)
        model = result["models"]["fixture"]
        expected = -.5 * math.log((math.exp(-1.8) + math.exp(-.6)) / 2) - .5
        contrast = model["contrasts"]["global_strong_fixed_minus_STOP0"]
        self.assertAlmostEqual(contrast["CE_difference"], expected)
        self.assertFalse(model["public_selection_available"])
        self.assertNotIn("innovation", model["policies"])
        self.assertEqual(model["conditional_failures_retained"], 20)
        self.assertEqual(model["policies"]["conditional_fixed"]["selected_failure_count"], 4)
        self.assertEqual(model["policies"]["STOP0"]["selected_failure_rate"], 0.)
        self.assertTrue(result["paired_source_indices_shared_across_models"])

    def test_policy_failure_mass_follows_each_public_selector_and_global_control(self):
        rows, features = [], {}
        for case in self.plan.calibration({"fixture": 0}):
            row = fixture_row(case)
            failed = ((case.conditional and ((case.choice, case.source_id, case.future_draw) in {(1, 0, 0), (2, 1, 1)}))
                      or (case.phase == "CAL_STOP0" and case.source_id == 0 and case.future_draw == 0)
                      or (case.phase == "CAL_STRONG_FIXED" and case.source_id == 1))
            if failed:
                row.update(failure="late_delivery_failure", full_invocation_return=-1.)
            rows.append(row)
            if case.conditional:
                features[case.prefix_key] = {view: np.ones(2, dtype=np.float64)
                                            for view in ("innovation", "input_history")}
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary); heads = {}
            for view, choice in (("innovation", 1), ("input_history", 2)):
                labels = np.ones((4, 5)); labels[:, choice] = .1
                heads[view] = save_head(directory / "fixture" / view, fit_public_ridge(np.ones((4, 2)), labels))
            frozen = {"predictors": {"heads": {"fixture": heads}, "conditional_fixed_suffix": {"fixture": 0}},
                      "global_static": {"choices": {"fixture": 0}}}
            model = analyze_calibration(rows, features, self.plan, frozen, directory, bootstrap=32)["models"]["fixture"]
        expected = {"innovation": 1, "input_history": 1, "conditional_fixed": 0, "STOP0": 1, "global_strong_fixed": 2}
        self.assertEqual(model["conditional_failures_retained"], 2)
        for policy, count in expected.items():
            summary = model["policies"][policy]
            self.assertEqual(summary["selected_failure_count"], count)
            self.assertEqual(summary["selected_request_count"], 4)
            self.assertEqual(summary["selected_failure_rate"], count / 4)


if __name__ == "__main__":
    unittest.main()
