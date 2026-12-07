"""Real SQLite recovery and a new process must execute the selected fitted head."""

import tempfile
from pathlib import Path
import unittest

from hepta_cells.retention import MacBudget, RetentionBank, fit_budget
from hepta_cells.retention_controls import Monolith, TASKS, panel
from hepta_cells.retention_next_use import qualify_next_use


class NextUseTests(unittest.TestCase):
    def test_trained_factor_and_monolith_cold_next_use(self):
        for kind, initial in (
            ("factor", RetentionBank(12, 1, TASKS, 7, "experts")),
            ("monolith", Monolith(12)),
        ):
            panels, inputs = {}, {}
            for task in TASKS:
                data = panel(23, "conflict", task, "train", rows=24)
                panels[task] = data["features"], data["targets"]
                inputs[task] = panel(23, "conflict", task, "confirmation", rows=4)[
                    "features"
                ]
            model, _ = fit_budget(initial, panels, TASKS, MacBudget(100000))
            self.assertNotEqual(initial.digest, model.digest)
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                digest = model.checkpoint(
                    root / "model", cursor=3, plan_sha256="a" * 64
                )
                result = qualify_next_use(
                    root,
                    model,
                    dict(
                        kind=kind,
                        checkpoint="model",
                        checkpoint_sha256=digest,
                        plan_sha256="a" * 64,
                        model_digest=model.digest,
                        identity=f"next-use-test-{kind}",
                    ),
                    inputs,
                )
                self.assertEqual(result["original_encoder_calls"], 3)
                self.assertEqual(result["cold_replay_encoder_calls"], 0)
                self.assertEqual(result["fresh_encoder_calls"], 3)
                self.assertTrue(result["fresh_predictions_equal"])


if __name__ == "__main__":
    unittest.main()
