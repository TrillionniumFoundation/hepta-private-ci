"""The finite campaign must preserve source separation and a reexecuted control."""

import json
from pathlib import Path
import tempfile
import unittest

from hepta_cells.improvement_study import run


class ImprovementStudyTests(unittest.TestCase):
    def test_sealed_campaign_with_independent_ordinary_reexecution(self):
        source = (
            Path(__file__).parents[1]
            / "qualification/cell-retention-closure-20261207/FINITE_IMPROVEMENT_PLAN.json"
        )
        plan = json.loads(source.read_text())
        plan.update(
            meta_training_seeds=[7],
            meta_validation_seeds=[13],
            confirmation_seeds=[23],
            meta_residuals=[0.0, 1.0],
            width=20,
            old_rows=32,
            fitness_rows=8,
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "plan.json").write_text(json.dumps(plan))
            result = run(root / "plan.json", root / "evidence")
            self.assertEqual(result["models"], 12)
            evidence = json.loads((root / "evidence/RESULT.json").read_text())
            sealed = json.loads((root / "evidence/SEALED_PROGRAMS.json").read_text())
            models = json.loads((root / "evidence/SEALED_MODELS.json").read_text())
            outer = json.loads((root / "evidence/OUTER_SEARCH.json").read_text())
            self.assertFalse(sealed["confirmation_generated"])
            self.assertFalse(models["confirmation_outer_labels_generated"])
            self.assertEqual(outer["independently_reexecuted_programs"], 12)
            self.assertTrue(evidence["ordinary_same_proposals_same_costs_same_losses"])
            self.assertTrue(evidence["ordinary_same_final_program"])
            self.assertFalse(
                evidence["generic_recursive_self_improvement_demonstrated"]
            )
            for row in evidence["models"]:
                self.assertEqual(row["old_function_preserved"], dict(A0=True, A1=True))
                self.assertTrue(row["next_use"]["fresh_predictions_equal"])
                self.assertLessEqual(
                    row["fit"]["dense_mac_used"], plan["inner_mac_cap"]
                )
            with self.assertRaises(FileExistsError):
                run(root / "plan.json", root / "evidence")


if __name__ == "__main__":
    unittest.main()
