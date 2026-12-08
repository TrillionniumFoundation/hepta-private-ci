"""Regression gates for the matched-layout qualification and unfair controls."""

import json
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np

from experiment import ROOT, verified_plan
from native_layout import (
    LocalHead, LocalObjective, SemanticLayout, owner_probe, panel,
    require_equal, run_native_case,
)
from adamw_layout import (
    AdamWLayout, adamw_block, analytic_controls, augmented, run_adamw_case,
)


PLAN, _MANIFEST = verified_plan()
CONFIG = PLAN["adamw_reference"]


class DifferentiationTests(unittest.TestCase):
    def test_source_integrity_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("PLAN.json", "SOURCE_MANIFEST.json"):
                shutil.copyfile(ROOT / name, root / name)
            manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
            for item in manifest["files"]:
                destination = root / item["vendored_path"]
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / item["vendored_path"], destination)
            verified_plan(root)
            altered = root / "vendor/hepta_cells/semantic.py"
            altered.write_bytes(altered.read_bytes() + b"\n# tamper probe\n")
            with self.assertRaisesRegex(ValueError, "pinned input differs"):
                verified_plan(root)

    def test_exact_comparator_distinguishes_signed_zero(self):
        with self.assertRaisesRegex(AssertionError, "exact mismatch"):
            require_equal(np.array([0.0]), np.array([-0.0]), "signed zero")

    def test_actual_hepta_dense_trajectory(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_native_case(PLAN, 17, None, directory, event_limit=14)
            self.assertTrue(result["bitwise_equivalent"])
            self.assertEqual(result["training_counts_per_arm"]["proposal_calls"], 14)
            self.assertEqual(result["inactive_parameter_changes"], 0)

    def test_actual_hepta_factor_trajectories(self):
        with tempfile.TemporaryDirectory() as directory:
            for rank in (1, 2):
                with self.subTest(rank=rank):
                    result = run_native_case(PLAN, 17, rank,
                        Path(directory)/str(rank), event_limit=14)
                    self.assertTrue(result["bitwise_equivalent"])
                    self.assertEqual(result["parameters_per_block"], 6*rank+2)

    def test_owner_successful_state_and_cold_receipt_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            initial = [LocalHead.initialize(4, 2, seed=t) for t in range(7)]
            layout = SemanticLayout("bank", initial)
            # A nonzero trained head ensures output assertions cannot just accept
            # an uninitialized zero producer.
            features = panel()[:8]
            layout.update(0, features, np.ones((8, 2)), 1, 0.03)
            result = owner_probe(layout, directory)
            self.assertEqual(set(result["statuses"].values()), {"committed"})
            self.assertTrue(result["all_state_applied"])
            self.assertEqual(result["first_provider_calls"], 3)
            self.assertEqual(result["cold_replay_provider_calls"], 0)

    def test_low_rank_function_gauge_is_not_sgd_update_equivalence(self):
        first = np.array([[0.25], [-0.5], [0.125], [0.75]])
        second = np.array([[0.5, -0.25]])
        head = LocalHead(first, np.zeros(2), second)
        gauge = LocalHead(first*2, np.zeros(2), second/2)
        features = panel()
        require_equal(head.predict(features), gauge.predict(features), "factor gauge")
        objective = LocalObjective("mse", 2, "gauge-test")
        _, gradient = objective.loss_and_gradient(head.predict(features), np.ones((16, 2)))
        trained = head.gradient_step(features, gradient, 0.03)
        transformed = gauge.gradient_step(features, gradient, 0.03)
        self.assertGreater(np.max(np.abs(
            trained.predict(features)-transformed.predict(features))), 1e-8)

    def test_adamw_all_schedules_match_complete_trajectories(self):
        with tempfile.TemporaryDirectory() as directory:
            for schedule in CONFIG["schedules"]:
                with self.subTest(schedule=schedule):
                    result = run_adamw_case(PLAN, 17, schedule,
                        Path(directory)/schedule, event_limit=42)
                    self.assertTrue(result["fair_bitwise_equivalent"])
                    self.assertEqual(result["arms"]["private_blocks"]["work_counts"],
                        result["arms"]["sparse_conditioned_bank"]["work_counts"])

    def test_first_adamw_step_matches_scalar_formula(self):
        weight, m, v = adamw_block(
            np.array([2.0]), np.zeros(1), np.zeros(1), np.array([-3.0]),
            1, CONFIG,
        )
        expected = 2*(1-0.02*0.1)-0.02*(-3)/(3+1e-8)
        self.assertAlmostEqual(float(weight[0]), expected, places=15)
        self.assertAlmostEqual(float(m[0]), -0.3, places=15)
        self.assertAlmostEqual(float(v[0]), 0.009, places=15)

    def test_fair_inactive_parameters_moments_and_clock_do_not_update(self):
        model = AdamWLayout("sparse_conditioned_bank", np.ones((7, 5)), CONFIG)
        features = augmented(panel())
        model.update(0, features, np.ones(16))
        before = model.snapshot()
        model.update(1, features, np.zeros(16))
        after = model.snapshot()
        for field in ("weights", "first", "second", "steps"):
            require_equal(before[field][0], after[field][0], field)

    def test_global_clock_only_changes_active_update(self):
        models = [AdamWLayout(kind, np.ones((7, 5)), CONFIG) for kind in (
            "private_blocks", "global_bias_step_only")]
        features = augmented(panel())
        for model in models:
            model.update(0, features, np.zeros(16))
        inactive = models[1].snapshot()
        for model in models:
            model.update(1, features, np.zeros(16))
        for field in ("first", "second", "steps"):
            require_equal(models[0].snapshot()[field], models[1].snapshot()[field], field)
        self.assertFalse(np.array_equal(models[0].weights[1], models[1].weights[1]))
        require_equal(inactive["weights"][0], models[1].weights[0], "inactive clock")

    def test_global_decay_moves_inactive_weight_without_moment_update(self):
        model = AdamWLayout("global_decay_only", np.ones((7, 5)), CONFIG)
        model.update(1, augmented(panel()), np.zeros(16))
        require_equal(model.weights[0], np.full(5, 1-0.02*0.1), "inactive decay")
        require_equal(model.first[0], np.zeros(5), "inactive m")
        require_equal(model.second[0], np.zeros(5), "inactive v")
        self.assertEqual(int(model.steps[0]), 0)

    def test_zero_gradient_is_not_absent_gradient(self):
        model = AdamWLayout("global_dense_zero_grad", np.ones((7, 5)), CONFIG)
        features = augmented(panel())
        model.update(0, features, np.zeros(16))
        before = model.snapshot()
        model.update(1, features, np.zeros(16))
        require_equal(model.first[0], before["first"][0]*CONFIG["beta1"], "zero m")
        require_equal(model.second[0], before["second"][0]*CONFIG["beta2"], "zero v")
        self.assertEqual(int(model.steps[0]), 2)
        self.assertFalse(np.array_equal(before["weights"][0], model.weights[0]))

    def test_additive_capacity_and_inactive_retention_closed_forms(self):
        result = analytic_controls(PLAN)
        designs = result["additive_capacity"]
        self.assertEqual(designs["additive_no_task_feature_interaction"]["design_rank"], 11)
        self.assertEqual(designs["padded_additive_no_interaction"]["total_parameter_scalars"], 35)
        self.assertEqual(designs["padded_additive_no_interaction"]["design_rank"], 11)
        self.assertEqual(designs["correct_task_conditioned_block_bank"]["design_rank"], 35)
        self.assertEqual(result["inactive_retention"]["fair_old_task_mse"], 0)
        self.assertGreater(result["inactive_retention"]["global_decay_old_task_mse"], 0)


if __name__ == "__main__":
    unittest.main()
