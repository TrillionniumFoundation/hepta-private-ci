"""Independent synthetic contract tests; these are not model efficacy results."""

import copy
import importlib.util
import math
from pathlib import Path
import sys
import unittest

import numpy as np


if __package__:
    from .sampled_training_plan_v3 import protocol
    from . import sampled_training_evaluation_plan_v3 as evaluation_plan
    from .sample_training_analysis import (
        BOOTSTRAP_SEED,
        IncompletePopulation,
        PROTOCOL_SHA256,
        analyze_development,
        canonical_digest,
        select_static,
        validate_registry,
    )
else:
    HERE = Path(__file__).resolve().parent
    SOURCE = HERE.parent / "source"
    sys.path.insert(0, str(SOURCE))
    PACKAGE = "experiments.multimodal_output_portfolio.joint_hepta_20261029"
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_training_plan_v3 import (
        protocol,
    )

    spec = importlib.util.spec_from_file_location(
        PACKAGE + ".sampled_training_evaluation_plan_v3",
        HERE / "sampled_training_evaluation_plan_v3.py",
    )
    evaluation_plan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluation_plan)
    from sample_training_analysis import (
        BOOTSTRAP_SEED,
        IncompletePopulation,
        PROTOCOL_SHA256,
        analyze_development,
        canonical_digest,
        select_static,
        validate_registry,
    )


BINDING = dict(
    source_sha256="a" * 64,
    protocol_sha256=PROTOCOL_SHA256,
    registry_sha256="b" * 64,
    rows_sha256="c" * 64,
)


def row(case, service, full, failure=None):
    return {
        "case": case,
        "case_id": canonical_digest(case),
        "failure": failure,
        "service_only_return": service,
        "net_with_audit_close": full,
    }


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = protocol()
        cls.models = evaluation_plan.model_population()
        cls.selection_rows = []
        for case in evaluation_plan.evaluation_cases("SELECTION"):
            failed = (
                case["model_id"] == cls.models[0]["model_id"]
                and case["source_id"] == 0
                and case["draw"] == 0
                and case["candidate_index"] == 0
            )
            value = -1.0 if failed else 0.2 + 0.005 * case["candidate_index"]
            cls.selection_rows.append(
                row(
                    case,
                    value,
                    value - 0.05,
                    "synthetic_failure_fixture" if failed else None,
                )
            )
        cls.selection = select_static(
            cls.selection_rows, cls.models, cls.protocol, **BINDING
        )
        lookup = {entry["model_id"]: index for index, entry in enumerate(cls.models)}
        cls.dev_rows = []
        for case in evaluation_plan.evaluation_cases(
            "DEV", selection=cls.selection["selected_candidate_indices"]
        ):
            budget_i = cls.protocol["budgets"].index(case["budget"])
            policy_i = evaluation_plan.POLICIES.index(case["policy"])
            value = (
                0.5
                + 0.03 * policy_i
                + 0.001 * lookup[case["model_id"]]
                + 0.01 * budget_i
                - 0.002 * case["source_id"]
                - 0.001 * case["draw"]
            )
            full = value - 0.02 - 0.002 * budget_i - 0.0005 * case["source_id"]
            failed = (
                case["model_id"] == cls.models[0]["model_id"]
                and case["source_id"] == 0
                and case["draw"] == 0
                and case["budget"] == 65
                and case["policy"] == "dynamic"
            )
            if failed:
                value, full = -1.0, -1.1
            cls.dev_rows.append(
                row(case, value, full, "synthetic_failure_fixture" if failed else None)
            )
        cls.development = analyze_development(
            cls.dev_rows,
            cls.models,
            cls.protocol,
            cls.selection,
            bootstrap_seed=BOOTSTRAP_SEED,
            **BINDING,
        )

    def test_complete_registry_and_exact_real_plan_population_counts(self):
        self.assertEqual(len(validate_registry(self.models, self.protocol)), 36)
        self.assertEqual(len(self.selection_rows), 28224)
        self.assertEqual(len(self.dev_rows), 46080)
        self.assertEqual(
            self.selection["candidate_counts_per_budget"],
            {"65": 1, "90": 5, "115": 23, "140": 46, "190": 49},
        )
        self.assertEqual(len(self.development["arm_contrasts"]), 32)
        self.assertEqual(
            sum(len(value) for value in self.development["policy_contrasts"].values()),
            72,
        )
        with self.assertRaises(IncompletePopulation):
            validate_registry(self.models[:4], self.protocol)

    def test_selection_budget_filters_and_full_candidate_failure_population(self):
        library = self.protocol["static_selection"]["candidates"]
        model_id = self.models[1]["model_id"]
        for budget in self.protocol["budgets"]:
            eligible = [
                index
                for index, candidate in enumerate(library)
                if candidate["required_credits"] <= budget
            ]
            self.assertEqual(
                self.selection["selected_candidate_indices"][model_id][str(budget)],
                max(eligible),
            )
        self.assertEqual(self.selection["failed_requests_retained"], 1)
        first = self.selection["candidate_statistics"][self.models[0]["model_id"]][0]
        self.assertEqual(first["request_count"], 16)
        self.assertEqual(first["failure_count"], 1)
        truth = -math.log((math.exp(2) + 15 * math.exp(-0.4)) / 16) / 2
        self.assertAlmostEqual(first["CE"]["service_only_return"], truth)

    def test_selection_ties_use_library_order_without_full_net_reselection(self):
        changed = []
        eligible = [
            i
            for i, candidate in enumerate(
                self.protocol["static_selection"]["candidates"]
            )
            if candidate["required_credits"] <= 90 and i != 0
        ]
        tied = set(eligible[:2])
        for original in self.selection_rows:
            replacement = dict(original)
            if original["case"]["candidate_index"] in tied:
                replacement["service_only_return"] = 0.9
                replacement["net_with_audit_close"] = (
                    -1 if original["case"]["candidate_index"] == min(tied) else 0.9
                )
            changed.append(replacement)
        result = select_static(changed, self.models, self.protocol, **BINDING)
        for model in self.models:
            self.assertEqual(
                result["selected_candidate_indices"][model["model_id"]]["90"], min(tied)
            )

    def test_dev_uses_one_population_moment_and_paired_source_bootstrap(self):
        model_id = self.models[1]["model_id"]
        values = [
            item["service_only_return"]
            for item in self.dev_rows
            if item["case"]["model_id"] == model_id
            and item["case"]["policy"] == "dynamic"
        ]
        truth = (
            -math.log(sum(math.exp(-2 * value) for value in values) / len(values)) / 2
        )
        result = self.development["models"][model_id]["policies"]["dynamic"]
        self.assertAlmostEqual(result["CE"]["service_only_return"], truth)
        average_budget_ce = (
            sum(
                value["CE"]["service_only_return"]
                for value in result["by_budget"].values()
            )
            / 5
        )
        self.assertNotAlmostEqual(truth, average_budget_ce, places=7)
        comparison = self.development["policy_contrasts"][model_id][
            "dynamic_minus_train_selected_fixed"
        ]
        for value in comparison["metrics"].values():
            self.assertAlmostEqual(value["CE_difference"], -0.06)
            for bound in value["nominal_source_bootstrap_CI95"]:
                self.assertAlmostEqual(bound, -0.06)
        indices = np.random.default_rng(BOOTSTRAP_SEED).integers(0, 16, size=(2000, 16))
        self.assertEqual(
            self.development["bootstrap_indices_sha256"],
            canonical_digest(indices.tolist()),
        )
        self.assertEqual(self.development["failed_requests_retained"], 1)

    def test_missing_duplicate_and_nonfinite_cells_fail_closed(self):
        for cells in (self.dev_rows[:-1], self.dev_rows[:-1] + [self.dev_rows[0]]):
            with self.assertRaises(IncompletePopulation):
                analyze_development(
                    cells,
                    self.models,
                    self.protocol,
                    self.selection,
                    bootstrap_seed=BOOTSTRAP_SEED,
                    **BINDING,
                )
        cells = list(self.dev_rows)
        cells[0] = {**cells[0], "service_only_return": float("nan")}
        with self.assertRaises(IncompletePopulation):
            analyze_development(
                cells,
                self.models,
                self.protocol,
                self.selection,
                bootstrap_seed=BOOTSTRAP_SEED,
                **BINDING,
            )

    def test_frozen_selection_seed_and_namespace_are_enforced(self):
        modified = copy.deepcopy(self.selection)
        model_id = self.models[1]["model_id"]
        modified["selected_candidate_indices"][model_id]["190"] = 0
        with self.assertRaisesRegex(ValueError, "frozen service-risk selector"):
            analyze_development(
                self.dev_rows,
                self.models,
                self.protocol,
                modified,
                bootstrap_seed=BOOTSTRAP_SEED,
                **BINDING,
            )
        for key, value in (
            ("seed", 9),
            ("namespace", "training-data-reused"),
            ("qualification", True),
        ):
            cells = list(self.selection_rows)
            case = {**cells[0]["case"], key: value}
            cells[0] = {**cells[0], "case": case, "case_id": canonical_digest(case)}
            with self.assertRaises(IncompletePopulation):
                select_static(cells, self.models, self.protocol, **BINDING)


if __name__ == "__main__":
    unittest.main(verbosity=2)
