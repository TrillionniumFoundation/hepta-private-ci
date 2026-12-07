"""Actual unstable gradients, budgeted correction and exact optimizer recovery."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from hepta_cells.retention import MacBudget, RetentionBank
from hepta_cells.retention_controls import Monolith
from hepta_cells.software_retention import BoundSoftwareBank
from hepta_cells.software_training import checkpoint_training, fit_stable_budget
from hepta_cells.software_training import optimizer_state, restore_training
from test_hepta_software_retention import ENCODER


class SoftwareTrainingTests(unittest.TestCase):
    def setUp(self):
        x = np.array([[0.0, 100.0, 0.0], [100.0, 100.0, 0.0]] * 4)
        self.panels = {
            "numeric": (x, np.array([[0.0], [1.0]] * 4)),
            "sequence": (x.copy(), np.array([[1.0], [0.0]] * 4)),
        }

    def test_backtracking_corrects_real_ascent_without_changing_input_basis(self):
        for raw in (
            RetentionBank(3, 1, ("numeric", "sequence"), 11, "experts"),
            Monolith(3, ("numeric", "sequence")),
        ):
            initial = BoundSoftwareBank(raw, ENCODER)
            before = self.panels["numeric"][0].copy()
            budget = MacBudget(1000000)
            model, receipt = fit_stable_budget(
                initial,
                self.panels,
                optimizer_state(("numeric", "sequence")),
                budget,
                max_updates=60,
            )
            self.assertEqual(receipt["accepted_updates"], 60)
            self.assertTrue(
                any(r["status"] == "loss_increased" for r in receipt["attempts"])
            )
            self.assertEqual(receipt["dense_mac"], budget.used)
            self.assertLessEqual(budget.used, budget.limit)
            np.testing.assert_array_equal(before, self.panels["numeric"][0])
            for task, (x, y) in self.panels.items():
                before_loss = np.mean((initial.head(task).predict(x) - y) ** 2)
                self.assertLess(
                    np.mean((model.head(task).predict(x) - y) ** 2), before_loss
                )
            for attempt in receipt["attempts"]:
                if attempt["status"] == "accepted":
                    self.assertLessEqual(attempt["after_loss"], attempt["before_loss"])
            self.assertNotEqual(model.digest, initial.digest)

    def test_failed_proposal_is_charged_and_retains_original_model(self):
        model = BoundSoftwareBank(Monolith(3, ("numeric",)), ENCODER)
        fitted, receipt = fit_stable_budget(
            model,
            self.panels,
            optimizer_state(("numeric",), max_backtracks=0),
            MacBudget(10000),
        )
        self.assertEqual(model.digest, fitted.digest)
        self.assertGreater(receipt["dense_mac"], 0)
        self.assertEqual(receipt["accepted_updates"], 0)
        self.assertEqual(receipt["stop"], "no_descent_within_backtracking_bound")

    def test_model_and_optimizer_cold_resume_reproduce_exact_updates(self):
        initial = BoundSoftwareBank(Monolith(3, ("numeric", "sequence")), ENCODER)
        state = optimizer_state(("numeric", "sequence"))
        full, _ = fit_stable_budget(
            initial, self.panels, state, MacBudget(100000), max_updates=7
        )
        first, receipt = fit_stable_budget(
            initial, self.panels, state, MacBudget(100000), max_updates=3
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "checkpoint"
            pin = checkpoint_training(
                path,
                first,
                receipt["optimizer_state"],
                phase_cursor=2,
                plan_sha256="2" * 64,
            )
            restored, restored_state, cursor = restore_training(
                path,
                manifest_sha256=pin,
                plan_sha256="2" * 64,
                encoder_identity=ENCODER,
            )
            self.assertEqual(cursor, 2)
            resumed, _ = fit_stable_budget(
                restored, self.panels, restored_state, MacBudget(100000), max_updates=4
            )
            self.assertEqual(full.digest, resumed.digest)
            self.assertEqual(state["update_cursor"], 0)


if __name__ == "__main__":
    unittest.main()
