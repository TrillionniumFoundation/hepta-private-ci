"""Canonical factor lift must match the direct function, not merely its shape."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from hepta_cells.retention import MacBudget, RetentionBank, fit_budget, training_mac
from hepta_cells.retention_controls import Monolith, TASKS, panel
from hepta_cells.software_retention import BoundSoftwareBank
from hepta_cells.software_training import checkpoint_training, fit_stable_budget
from hepta_cells.software_training import optimizer_state, restore_training
from test_hepta_software_retention import ENCODER


class FunctionGeometryTests(unittest.TestCase):
    def test_private_lift_matches_monolith_every_update_and_keeps_other_functions(self):
        factor, direct = RetentionBank(12, 1, TASKS, 11, "experts"), Monolith(12)
        data = {t: panel(11, "conflict", t, "train", rows=32) for t in TASKS}
        for task in TASKS * 8:
            x, y = data[task]["features"], data[task]["targets"]
            before = {
                t: factor.head(t).predict(data[t]["features"])
                for t in TASKS
                if t != task
            }
            factor, receipt = factor.private_function_step(task, x, y, 0.05)
            direct, baseline = direct.step(task, x, y, 0.05)
            for t in TASKS:
                h = factor.head(t)
                np.testing.assert_array_equal(h.first @ h.second, direct.head(t).first)
                np.testing.assert_array_equal(h.bias, direct.head(t).bias)
                np.testing.assert_array_equal(
                    h.predict(data[t]["features"]),
                    direct.head(t).predict(data[t]["features"]),
                )
                if t != task:
                    np.testing.assert_array_equal(
                        before[t], h.predict(data[t]["features"])
                    )
            self.assertEqual(
                receipt["forward_mac"] + receipt["gradient_mac"],
                baseline["forward_mac"] + baseline["gradient_mac"] + 12,
            )
            self.assertEqual(receipt["parameter_payload_written_bytes"], 14 * 8)
            self.assertEqual(receipt["optimizer_payload_written_bytes"], 8)

    def test_shared_or_higher_rank_owner_refused_and_budget_charges_conversion(self):
        data = panel(23, "conflict", "A", "train", rows=16)
        for model in (
            RetentionBank(12, 1, TASKS, 11),
            RetentionBank(12, 2, ("A",), 11),
        ):
            with self.assertRaisesRegex(ValueError, "isolated rank-1"):
                model.private_function_step(
                    "A", data["features"], data["targets"], 0.05
                )
        model = RetentionBank(12, 1, ("A",), 11)
        cost = training_mac(model, "A", 16, geometry="function_space_private")
        budget = MacBudget(3 * cost)
        fitted, receipt = fit_budget(
            model,
            {"A": (data["features"], data["targets"])},
            ("A",),
            budget,
            geometry="function_space_private",
        )
        self.assertEqual(receipt["steps"], 3)
        self.assertEqual(budget.used, 3 * cost)
        self.assertNotEqual(fitted.digest, model.digest)

    def test_software_optimizer_geometry_survives_cold_training_resume(self):
        x = np.array([[0.0, 100.0, 0.0], [100.0, 100.0, 0.0]] * 4)
        panels = {"numeric": (x, np.array([[0.0], [1.0]] * 4))}
        initial = BoundSoftwareBank(RetentionBank(3, 1, ("numeric",), 11), ENCODER)
        state = optimizer_state(("numeric",), geometry="function_space_private")
        full, _ = fit_stable_budget(
            initial, panels, state, MacBudget(100000), max_updates=7
        )
        partial, receipt = fit_stable_budget(
            initial, panels, state, MacBudget(100000), max_updates=3
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "checkpoint"
            pin = checkpoint_training(
                root,
                partial,
                receipt["optimizer_state"],
                phase_cursor=1,
                plan_sha256="3" * 64,
            )
            model, recovered, _ = restore_training(
                root,
                manifest_sha256=pin,
                plan_sha256="3" * 64,
                encoder_identity=ENCODER,
            )
            self.assertEqual(recovered["geometry"], "function_space_private")
            resumed, _ = fit_stable_budget(
                model, panels, recovered, MacBudget(100000), max_updates=4
            )
            self.assertEqual(full.digest, resumed.digest)


if __name__ == "__main__":
    unittest.main()
