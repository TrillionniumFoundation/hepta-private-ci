"""Gradient, invariant and cold-resumption proofs on synthetic head fixtures."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from hepta_cells.retention import MacBudget, RetentionBank, training_mac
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


class ReadoutReuseTests(unittest.TestCase):
    def test_gradient_and_every_old_array_are_preserved(self):
        bank = RetentionBank(8, 2, ("numeric", "sequence"), 817)
        group = bank.groups[0]
        group.second[:] = [[[0.7], [-0.2]], [[0.4], [0.2]]]
        group.bias[:, 0] = [0.3, -0.1]
        group.steps[:] = [7, 0]
        x = np.random.default_rng(918).normal(size=(12, 8))
        y = (x[:, :1] > 0).astype(float)
        head = bank.head("sequence")
        projected = x @ head.first
        rate, epsilon = 0.03, 1e-6
        fitted, receipt = bank.readout_step("sequence", x, y, rate)
        new = fitted.head("sequence")

        def loss(v, bias):
            return float(np.mean((projected @ v + bias - y) ** 2))

        finite = np.zeros_like(head.second)
        for i in range(2):
            high, low = head.second.copy(), head.second.copy()
            high[i, 0] += epsilon
            low[i, 0] -= epsilon
            finite[i, 0] = (loss(high, head.bias) - loss(low, head.bias)) / (
                2 * epsilon
            )
        bias_gradient = (
            loss(head.second, head.bias + epsilon)
            - loss(head.second, head.bias - epsilon)
        ) / (2 * epsilon)
        np.testing.assert_allclose(
            (head.second - new.second) / rate, finite, atol=1e-8, rtol=0
        )
        np.testing.assert_allclose(
            (head.bias - new.bias) / rate, bias_gradient, atol=1e-8, rtol=0
        )
        after = fitted.groups[0]
        self.assertEqual(group.first.tobytes(), after.first.tobytes())
        self.assertEqual(group.second[0].tobytes(), after.second[0].tobytes())
        self.assertEqual(group.bias[0].tobytes(), after.bias[0].tobytes())
        self.assertEqual(group.steps[0].tobytes(), after.steps[0].tobytes())
        self.assertEqual(
            receipt["forward_mac"] + receipt["gradient_mac"],
            training_mac(bank, "sequence", len(x), geometry="frozen_readout"),
        )

    def test_projected_trace_and_checkpoint_resume(self):
        x = np.random.default_rng(713).normal(size=(16, 8)) * 10
        y = (x[:, :1] > 0).astype(float)
        parent = BoundSoftwareBank(RetentionBank(8, 1, ("numeric",), 11), IDENTITY)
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
            geometry="frozen_readout",
            max_updates=12,
        )
        self.assertEqual(len(receipt["attempts"]), 12)
        self.assertEqual(receipt["accepted_updates"], 12)
        projected = x @ parent.head("sequence").first
        expected_rate = min(
            0.05, len(x) / (2 * (float(np.sum(projected * projected)) + len(x)))
        )
        self.assertEqual(
            receipt["optimizer_state"]["initial_rates"]["sequence"], expected_rate
        )
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "checkpoint"
            pin = checkpoint_training(
                path,
                fitted,
                receipt["optimizer_state"],
                phase_cursor=2,
                plan_sha256="f" * 64,
            )
            restored, state, cursor = restore_training(
                path,
                manifest_sha256=pin,
                plan_sha256="f" * 64,
                encoder_identity=IDENTITY,
            )
            self.assertEqual(cursor, 2)
            resumed, resumed_receipt = fit_joint_budget(
                restored,
                panels,
                ["sequence"],
                MacBudget(1000000),
                geometry="frozen_readout",
                max_updates=8,
                state=state,
            )
        direct, direct_receipt = fit_joint_budget(
            parent,
            panels,
            ["sequence"],
            MacBudget(1000000),
            geometry="frozen_readout",
            max_updates=20,
        )
        self.assertEqual(resumed.digest, direct.digest)
        self.assertEqual(
            canonical(resumed_receipt["optimizer_state"]),
            canonical(direct_receipt["optimizer_state"]),
        )
        self.assertEqual(
            parent.head("numeric").first.tobytes(),
            direct.head("numeric").first.tobytes(),
        )
        self.assertEqual(
            receipt["dense_mac"] + resumed_receipt["dense_mac"],
            direct_receipt["dense_mac"],
        )


if __name__ == "__main__":
    unittest.main()
