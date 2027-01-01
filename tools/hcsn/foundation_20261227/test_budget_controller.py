"""Actual stored-policy consumption, public history, budget and base binding."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from tools.hcsn.foundation_20261227.budget_controller import BudgetAwareController, write_assignment
from tools.hcsn.foundation_20261227.compact import CompactProgrammableStem, write_compact_model
from tools.hcsn.foundation_20261227.plant_task import apply_budget


class BudgetControllerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hcsn-budget-controller-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.base_path = self.directory / "base"
        write_compact_model(self.base_path)
        self.base = CompactProgrammableStem(self.base_path)
        self.addCleanup(self.base.reader.close)
        self.assignment_path = self.directory / "assignment"
        self.manifest = write_assignment(self.assignment_path, self.base)

    def load(self):
        result = BudgetAwareController(self.base, self.assignment_path)
        self.addCleanup(result.close)
        return result

    def test_uses_actual_stored_weights_without_rebuilding_them_during_execution(self):
        self.assertEqual(self.manifest["counts"]["parameter_scalars"], 324)
        self.assertEqual(self.manifest["counts"]["buffer_scalars"], 1)
        with patch("tools.hcsn.foundation_20261227.budget_controller.direct_assignment",
                   side_effect=AssertionError("runtime weight regeneration forbidden")):
            model = self.load()
            remaining, nonzero = .9, 0
            for tick in range(64):
                public = [.1 * np.sin(.11 * tick), .8, .3, remaining / .9]
                original = self.base.field("CTRL", public)
                command, details = model(public)
                self.assertEqual(model.last_diagnostics["remaining_ticks"], 64 - tick)
                self.assertLessEqual(abs(command), model.last_diagnostics["pacing_limit"])
                np.testing.assert_array_equal(details["features"][1:], original[1:])
                self.assertEqual(command, details["features"][0])
                _, remaining, _ = apply_budget(command, remaining, .1)
                self.assertGreaterEqual(remaining, 0)
                nonzero += command != 0
            self.assertGreater(nonzero, 0)
            # With one step remaining, the declared L1 fee exceeds the possible
            # immediate tracking benefit in this bounded input example.
            self.assertEqual(command, 0)
            with self.assertRaisesRegex(ValueError, "episode exhausted"):
                model([0, .8, .3, remaining / .9])

    def test_cold_policy_replays_identical_public_history_without_hidden_inputs(self):
        first, second = self.load(), self.load()
        self.assertEqual(first.model_digest, second.model_digest)
        inputs = np.random.default_rng(971327).uniform([-1, -1, 0, 0], [1, 1, 1, 1], (32, 4))
        for public in inputs:
            command_a, a = first(public)
            command_b, b = second(public)
            self.assertEqual(command_a, command_b)
            self.assertEqual(first.velocity, second.velocity)
            np.testing.assert_array_equal(a["features"], b["features"])
        with self.assertRaises(ValueError):
            first([0, 0, .2, .5, 123])

    def test_bound_parent_change_rejects_and_empty_budget_produces_zero(self):
        model = self.load()
        command, _ = model([-.5, .7, .8, 0])
        self.assertEqual(command, 0)
        self.base.heads[0, 0, 0] += np.float32(.125)
        with self.assertRaisesRegex(ValueError, "base changed"):
            model([-.5, .7, .8, 1])


if __name__ == "__main__":
    unittest.main()
