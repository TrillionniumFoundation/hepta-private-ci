"""Numerical descent and resumed-state tests use declared synthetic fixtures."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from hepta_cells.retention import MacBudget, RetentionBank
from hepta_cells.retention_controls import Monolith
from hepta_cells.software_joint_training import fit_joint_budget
from hepta_cells.software_retention import BoundSoftwareBank, canonical
from hepta_cells.software_training import checkpoint_training, restore_training


IDENTITY = dict(
    model_repository="fixture/no-foundation-run",
    model_revision="a" * 40,
    weight_files={"fixture.safetensors": "b" * 64},
    tokenizer_sha256="c" * 64,
    prompt_template_sha256="d" * 64,
    backend_sha256="e" * 64,
    hidden_layer=-1,
    normalization="synthetic identity features",
)


class JointTrainingTests(unittest.TestCase):
    def test_trace_descent_and_actual_optimizer_resume(self):
        x = np.random.default_rng(772).normal(size=(16, 4)) * 100
        panels = {"numeric": (x, (x[:, :1] > 0).astype(float))}
        parent = BoundSoftwareBank(Monolith(4, ("numeric",)), IDENTITY)
        fitted, receipt = fit_joint_budget(
            parent,
            panels,
            ["numeric"],
            MacBudget(1000000),
            geometry="factor",
            max_updates=12,
        )
        self.assertEqual(receipt["accepted_updates"], 12)
        self.assertEqual(len(receipt["attempts"]), 12)
        self.assertTrue(
            all(a["after_loss"] <= a["before_loss"] for a in receipt["attempts"])
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "checkpoint"
            pin = checkpoint_training(
                path,
                fitted,
                receipt["optimizer_state"],
                phase_cursor=1,
                plan_sha256="f" * 64,
            )
            restored, state, cursor = restore_training(
                path,
                manifest_sha256=pin,
                plan_sha256="f" * 64,
                encoder_identity=IDENTITY,
            )
            self.assertEqual(cursor, 1)
            resumed, resumed_receipt = fit_joint_budget(
                restored,
                panels,
                ["numeric"],
                MacBudget(1000000),
                geometry="factor",
                max_updates=8,
                state=state,
            )
        direct, direct_receipt = fit_joint_budget(
            parent,
            panels,
            ["numeric"],
            MacBudget(1000000),
            geometry="factor",
            max_updates=20,
        )
        self.assertEqual(resumed.digest, direct.digest)
        self.assertEqual(
            canonical(resumed_receipt["optimizer_state"]),
            canonical(direct_receipt["optimizer_state"]),
        )
        self.assertEqual(
            receipt["dense_mac"] + resumed_receipt["dense_mac"],
            direct_receipt["dense_mac"],
        )

    def test_shared_updates_obey_old_train_and_joint_bounds(self):
        x = np.random.default_rng(819).normal(size=(16, 4)) * 10
        y = (x[:, :1] > 0).astype(float)
        parent = BoundSoftwareBank(RetentionBank(4, 1, ("numeric",), 11), IDENTITY)
        parent, _ = fit_joint_budget(
            parent,
            {"numeric": (x, y)},
            ["numeric"],
            MacBudget(1000000),
            geometry="function_space_private",
            max_updates=20,
        )
        parent = parent.register_task("sequence", owner_task="numeric", layout="shared")
        panels = {"numeric": (x, y), "sequence": (x, 1 - y)}
        fitted, receipt = fit_joint_budget(
            parent,
            panels,
            ["sequence"],
            MacBudget(1000000),
            geometry="factor",
            max_updates=32,
            retention_tolerance=0.005,
        )
        state = receipt["optimizer_state"]
        self.assertLessEqual(
            state["current_train_mse"]["numeric"],
            state["old_reference_mse"]["numeric"] + 0.005,
        )
        self.assertGreater(receipt["accepted_updates"], 0)
        self.assertTrue(
            all(
                a["joint_descent"] and a["old_train_retained"]
                for a in receipt["attempts"]
                if a["status"] == "accepted"
            )
        )
        self.assertLessEqual(receipt["dense_mac"], 1000000)
        changed = {**panels, "sequence": (x + 0.001, 1 - y)}
        with self.assertRaisesRegex(ValueError, "different data"):
            fit_joint_budget(
                fitted,
                changed,
                ["sequence"],
                MacBudget(1000000),
                geometry="factor",
                state=state,
            )


if __name__ == "__main__":
    unittest.main()
