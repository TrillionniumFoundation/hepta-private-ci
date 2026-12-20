"""Paired accounting regressions; fixture values are not efficacy evidence."""

from copy import deepcopy
from dataclasses import FrozenInstanceError
import unittest

from .improvement_confirmation import (
    ARMS,
    freeze_confirmation_design,
    summarize_confirmation,
)


def fixture(seeds=(41,)):
    plan = dict(
        confirmation_seeds=list(seeds),
        confirmation_families=["correlated_gaussian", "student_t5", "rademacher"],
        confirmation_residuals=[0.25, 0.75],
        inner_mac_cap=2000,
    )
    pins = dict(
        parent="parent-program",
        generation1="first-program",
        generation2="second-program",
        ordinary_search="first-program",
    )
    arms = {arm: dict(program_digest=pins[arm]) for arm in ARMS}
    rows = []
    for index, seed in enumerate(seeds):
        for family_index, family in enumerate(plan["confirmation_families"]):
            case = f"confirmation/{seed}/{family}"
            for arm in ARMS:
                selected = arm in ("generation1", "ordinary_search")
                # Seed one has mean delta -2; seed two has mean delta +2.
                delta = family_index * 2 if index else -family_index - 1
                rows.append(
                    dict(
                        seed=seed,
                        family=family,
                        residual=plan["confirmation_residuals"][index % 2],
                        partition="confirmation",
                        directory=case,
                        initial_digest=f"initial:{case}",
                        initial_checkpoint_sha256=f"checkpoint:{case}",
                        fit=dict(
                            label=arm,
                            program_digest=pins[arm],
                            initial_digest=f"initial:{case}",
                            selected_digest=f"{pins[arm]}:{case}",
                            dense_mac_used=1000 - 100 * (family_index + 1)
                            if selected
                            else 1000,
                        ),
                        metrics={
                            "B": {"observed_mse": 10.0 + delta if selected else 10.0}
                        },
                    )
                )
    return plan, arms, rows


class ConfirmationTests(unittest.TestCase):
    def test_three_families_count_as_one_seed_and_keep_raw_case_values(self):
        plan, arms, rows = fixture()
        design = freeze_confirmation_design(plan, arms, "first-program")
        paired, summary = summarize_confirmation(rows, design)
        self.assertEqual([r["mse_delta"] for r in paired], [-1.0, -2.0, -3.0])
        self.assertEqual(
            summary["seed_aggregates"],
            [
                dict(
                    seed=41,
                    family_count=3,
                    mean_raw_mse_delta=-2.0,
                    mean_saved_dense_mac=200.0,
                )
            ],
        )
        self.assertEqual(summary["independent_seed_groups"], 1)
        self.assertEqual(summary["paired_family_cases"], 3)
        self.assertEqual(summary["status"], "DESCRIPTIVE_ONLY")
        self.assertFalse(summary["inferential_claims"])

    def test_seed_means_have_equal_weight_and_ordinary_equivalence_is_explicit(self):
        plan, arms, rows = fixture((41, 72))
        design = freeze_confirmation_design(plan, arms, "first-program")
        _, summary = summarize_confirmation(list(reversed(rows)), design)
        self.assertEqual(summary["mean_seed_raw_mse_delta"], 0.0)
        self.assertEqual(summary["mean_seed_saved_dense_mac"], 200.0)
        self.assertEqual(summary["independent_seed_groups"], 2)
        self.assertEqual(
            summary["ordinary_control"],
            dict(
                same_program=True,
                same_candidate_models=True,
                same_case_mse=True,
                same_case_dense_mac=True,
                equivalent_on_recorded_confirmation=True,
            ),
        )
        changed = deepcopy(rows)
        changed[3]["metrics"]["B"]["observed_mse"] += 1.0
        _, summary = summarize_confirmation(changed, design)
        self.assertFalse(summary["ordinary_control"]["same_case_mse"])
        self.assertFalse(
            summary["ordinary_control"]["equivalent_on_recorded_confirmation"]
        )

    def test_missing_arm_missing_family_and_duplicate_case_are_rejected(self):
        plan, arms, rows = fixture()
        design = freeze_confirmation_design(plan, arms, "first-program")
        for changed in (rows[:-1], rows[:-4], rows + [deepcopy(rows[0])]):
            with self.subTest(length=len(changed)), self.assertRaises(ValueError):
                summarize_confirmation(changed, design)

    def test_primary_is_frozen_before_better_confirmation_arm_is_seen(self):
        plan, arms, rows = fixture()
        design = freeze_confirmation_design(plan, arms, "first-program")
        for row in rows:
            if row["fit"]["label"] == "generation2":
                row["metrics"]["B"]["observed_mse"] = 0.0
        arms["generation1"]["program_digest"] = "changed-after-freeze"
        plan["confirmation_seeds"].append(100)
        with self.assertRaises(FrozenInstanceError):
            design.primary_arm = "generation2"
        _, summary = summarize_confirmation(rows, design)
        self.assertEqual(
            summary["design"]["primary_comparison"],
            dict(
                candidate_arm="generation1",
                candidate_program_digest="first-program",
                reference_arm="parent",
                reference_program_digest="parent-program",
                selection_source="meta_validation",
                frozen_before_confirmation=True,
            ),
        )
        self.assertEqual(summary["mean_seed_raw_mse_delta"], -2.0)

    def test_different_program_initial_state_or_recorded_budget_is_rejected(self):
        plan, arms, rows = fixture()
        design = freeze_confirmation_design(plan, arms, "first-program")
        for field, value in (
            ("program_digest", "substituted"),
            ("initial_digest", "another-initial"),
            ("dense_mac_used", 2001),
        ):
            changed = deepcopy(rows)
            changed[1]["fit"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                summarize_confirmation(changed, design)
        changed = deepcopy(rows)
        changed[1]["initial_checkpoint_sha256"] = "another-checkpoint"
        with self.assertRaises(ValueError):
            summarize_confirmation(changed, design)

    def test_raw_mse_is_not_clipped_and_nonfinite_values_are_rejected(self):
        plan, arms, rows = fixture()
        design = freeze_confirmation_design(plan, arms, "first-program")
        rows[1]["metrics"]["B"]["observed_mse"] = 1010.0
        paired, _ = summarize_confirmation(rows, design)
        self.assertEqual(paired[0]["mse_delta"], 1000.0)
        for value in (float("inf"), float("nan"), -1.0):
            rows[1]["metrics"]["B"]["observed_mse"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                summarize_confirmation(rows, design)


if __name__ == "__main__":
    unittest.main()
