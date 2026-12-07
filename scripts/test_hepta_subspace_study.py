"""A complete small transfer campaign must seal selection before confirmation."""

import json
from pathlib import Path
import tempfile
import unittest

from hepta_cells.subspace_study import ARMS, run


class SubspaceStudyTests(unittest.TestCase):
    def test_all_controls_preserved_and_cold_serving_uses_fitted_functions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = dict(
                schema="hepta.sample-limited-transfer.v1",
                phase="development",
                model_seeds=[7],
                arms=list(ARMS),
                conditions=["shared", "conflict", "mixed"],
                width=8,
                old_rows=16,
                new_rows=4,
                development_rows=8,
                confirmation_rows=4,
                noise=0.05,
                mac_per_phase=100000,
                retention_tolerance=0.0,
                parameter_price=0.0001,
            )
            path = root / "plan.json"
            path.write_text(json.dumps(plan))
            result = run(path, root / "evidence")
            self.assertEqual(result["models"], 9)
            evidence = json.loads((root / "evidence/RESULT.json").read_text())
            sealed = json.loads((root / "evidence/SEALED_MODELS.json").read_text())
            self.assertFalse(sealed["confirmation_generated"])
            for model in evidence["models"]:
                self.assertEqual(
                    model["old_function_preserved"], dict(A0=True, A1=True)
                )
                self.assertTrue(model["next_use"]["fresh_predictions_equal"])
                self.assertLess(
                    model["dense_function_matched_control"][
                        "maximum_prediction_difference"
                    ],
                    1e-12,
                )
                self.assertFalse(
                    model["dense_function_matched_control"]["independent_training_run"]
                )
                for phase in model["phases"]:
                    self.assertLessEqual(
                        phase["dense_mac_used"], phase["dense_mac_cap"]
                    )
            with self.assertRaises(FileExistsError):
                run(path, root / "evidence")


if __name__ == "__main__":
    unittest.main()
