"""Statistical/identity contract fixtures; no real model or scientific result."""

import copy
from dataclasses import asdict
import math
import unittest

from .sampled_action_cv_analysis_v1 import (
    analyze_test,
    select_static,
    validate_rows,
    validate_selection,
)
from .sampled_action_cv_plan_v1 import (
    ARMS,
    BUDGETS,
    all_runs,
    evaluation_cases,
    identity,
    model_population,
    media_update_cases,
    update_cases,
)


SOURCE = "3" * 64
REGISTRY = "4" * 64


def models(qualification=False):
    return [
        {**descriptor, "model_sha256": "2" * 64, "packet_sha256": "1" * 64}
        for descriptor in model_population()
    ]


def rows_for(cases, population):
    entries = {row["model_id"]: row for row in population}
    result = []
    for actual_case in cases:
        case = asdict(actual_case) if not isinstance(actual_case, dict) else actual_case
        if case["role"] == "SELECTION":
            value = 0.3 + 0.001 * case["candidate_index"] + 0.002 * case["source_id"]
        else:
            value = 0.3 + 0.005 * case["source_id"] + case["budget"] / 10000
            if entries[case["model_id"]]["arm"] == ARMS[1]:
                value += 0.01
        result.append(
            {
                "case": case,
                "case_id": identity(case),
                "failure": None,
                "model_sha256": entries[case["model_id"]]["model_sha256"],
                "service_only_return": value,
                "net_with_audit_close": value - 0.02,
            }
        )
    return result


class NewStudyAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = models()
        cases = evaluation_cases("SELECTION")
        cls.selection_rows = rows_for(cases, cls.models)
        cls.selection = select_static(
            cls.selection_rows,
            cls.models,
            source_sha256=SOURCE,
            registry_sha256=REGISTRY,
            rows_sha256=identity(cls.selection_rows),
        )
        cls.test_cases = evaluation_cases(
            "TEST", choices=cls.selection["selected_candidate_indices"]
        )
        cls.test_rows = rows_for(cls.test_cases, cls.models)

    def test_complete_frozen_selection_and_no_qualification_shortcut(self):
        with self.assertRaises(ValueError):
            evaluation_cases("TEST")
        for row in self.selection["selected_candidate_indices"].values():
            self.assertEqual(row["65"], 0)
            self.assertGreater(row["190"], 0)
        changed = copy.deepcopy(self.selection)
        changed["selected_candidate_indices"][self.models[0]["model_id"]]["190"] = 0
        with self.assertRaises(ValueError):
            validate_selection(changed, self.models, SOURCE, REGISTRY)
        with self.assertRaises(ValueError):
            validate_rows(
                self.selection_rows, self.models, "SELECTION", qualification=True
            )

    def test_full_population_and_distinct_matched_TRAIN_identity(self):
        self.assertEqual(len(self.models), 20)
        self.assertEqual(len(self.selection_rows), 15680)
        self.assertEqual(len(self.test_rows), 25600)
        self.assertEqual(len({row["case_id"] for row in self.test_rows}), 25600)
        cases = 0
        for ancestor, arm, replicate in all_runs():
            for update in range(32):
                for new, old in zip(
                    update_cases(ancestor, arm, replicate, update),
                    media_update_cases(
                        ancestor, "joint_media_cv_anchor", replicate, update
                    ),
                    strict=True,
                ):
                    self.assertEqual(
                        (
                            new.source_id,
                            new.budget,
                            new.position,
                            new.namespace,
                            new.seed,
                        ),
                        (
                            old.source_id,
                            old.budget,
                            old.position,
                            old.namespace,
                            old.seed,
                        ),
                    )
                    self.assertNotEqual(new.case_id, old.case_id)
                    self.assertEqual(new.matched_media_cv_case_id, old.case_id)
                    cases += 1
        self.assertEqual(cases, 2560)

    def test_missing_wrong_role_and_nonfinite_cells_cannot_be_dropped(self):
        choices = self.selection["selected_candidate_indices"]
        with self.assertRaises(ValueError):
            validate_rows(self.test_rows[:-1], self.models, "TEST", selection=choices)
        rows = list(self.test_rows)
        rows[0] = {**rows[0], "case": {**rows[0]["case"], "role": "DEV"}}
        with self.assertRaises(ValueError):
            validate_rows(rows, self.models, "TEST", selection=choices)
        rows[0] = {**self.test_rows[0], "service_only_return": float("nan")}
        with self.assertRaises(ValueError):
            validate_rows(rows, self.models, "TEST", selection=choices)
        rows[0] = {**self.test_rows[0], "failure": "retained_fixture_failure"}
        self.assertEqual(
            len(validate_rows(rows, self.models, "TEST", selection=choices)), 25600
        )

    def test_exact_return_shift_has_paired_constant_CE_and_interval(self):
        report = analyze_test(
            self.test_rows,
            self.models,
            self.selection,
            source_sha256=SOURCE,
            registry_sha256=REGISTRY,
            rows_sha256=identity(self.test_rows),
        )
        self.assertEqual(len(report["arm_contrasts"]), 8)
        self.assertEqual(len(report["policy_contrasts"]), 20)
        for contrast in report["arm_contrasts"]:
            for metric in ("service_only_return", "net_with_audit_close"):
                value = contrast["metrics"][metric]
                self.assertAlmostEqual(value["CE_difference"], 0.01, delta=2e-14)
                for endpoint in value["nominal_source_bootstrap_CI95"]:
                    self.assertAlmostEqual(endpoint, 0.01, delta=2e-14)
        first = self.models[0]["model_id"]
        expected = (
            0.3 - math.log(math.fsum(math.exp(-0.01 * s) for s in range(16)) / 16) / 2
        )
        expected -= math.log(math.fsum(math.exp(-0.0002 * b) for b in BUDGETS) / 5) / 2
        actual = report["models"][first]["policies"]["dynamic"]["CE"][
            "service_only_return"
        ]
        self.assertAlmostEqual(actual, expected, delta=2e-14)
        self.assertFalse(report["training_seed_uncertainty_covered"])

    def test_old_or_differently_bound_selection_cannot_enter_new_TEST(self):
        for key, value in (
            ("source_sha256", "a" * 64),
            ("qualification", True),
            ("protocol_sha256", "b" * 64),
        ):
            changed = {
                **self.selection,
                "binding": {**self.selection["binding"], key: value},
            }
            with self.assertRaises(ValueError):
                validate_selection(changed, self.models, SOURCE, REGISTRY)
        rows = list(self.test_rows)
        rows[0] = {**rows[0], "model_sha256": "c" * 64}
        with self.assertRaises(ValueError):
            validate_rows(
                rows,
                self.models,
                "TEST",
                selection=self.selection["selected_candidate_indices"],
            )


if __name__ == "__main__":
    unittest.main()
