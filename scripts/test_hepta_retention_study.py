"""The complete runner seals all candidates before generating confirmation."""

import json
from pathlib import Path
import tempfile
import unittest

from hepta_cells.retention_study import LEARNERS, LOOKUPS, run


class StudyTests(unittest.TestCase):
    def test_complete_small_campaign_preserves_all_arms_and_cold_next_use(self):
        plan = dict(
            schema="hepta.retention-continual-protocol.v1",
            phase="development",
            model_seeds=[17],
            conditions=["shared", "conflict"],
            arms=list(LEARNERS + LOOKUPS),
            width=3,
            train_rows=8,
            development_rows=8,
            confirmation_rows=4,
            mac_per_phase=10000,
            learning_rate=0.05,
            retention_tolerance=0.005,
            parameter_price=0.0001,
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "plan.json"
            path.write_text(json.dumps(plan))
            summary = run(path, root / "run")
            self.assertEqual((summary["models"], summary["retrieval_arms"]), (10, 6))
            result = json.loads((root / "run" / "RESULT.json").read_text())
            seal = json.loads((root / "run" / "SEALED_MODELS.json").read_text())
            self.assertFalse(seal["confirmation_generated"])
            for model in result["models"]:
                self.assertEqual(model["next_use"]["fresh_encoder_calls"], 3)
                self.assertEqual(model["next_use"]["cold_replay_encoder_calls"], 0)
                for phase in model["selected"]:
                    self.assertLessEqual(phase["mac_used"], phase["mac_cap"])
            with self.assertRaises(FileExistsError):
                run(path, root / "run")


if __name__ == "__main__":
    unittest.main()
