"""396 real requests through fitting, pre-CAL freezing and global controls.

The dedicated qualification launcher supplies a complete frozen source manifest;
the test deliberately does not mock source verification or runtime execution.
"""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

import torch

from .model import JointGenerator, tensor_digest
from .sampled_branch_headroom_v3 import run


class SampledHeadroomIntegrationTests(unittest.TestCase):
    def test_actual_global_controls_public_fit_and_CAL_freeze(self):
        source_manifest = Path(os.environ["HEPTA_HEADROOM_SOURCE_MANIFEST"])
        source_sha = os.environ["HEPTA_HEADROOM_SOURCE_SHA256"]
        retained = os.environ.get("HEPTA_QUALIFICATION_OUTPUT_ROOT")
        temporary = None if retained else tempfile.TemporaryDirectory()
        root = Path(retained) / "headroom-pipeline" if retained else Path(temporary.name)
        root.mkdir(parents=True, exist_ok=not retained)
        try:
            torch.set_num_threads(1); torch.manual_seed(481)
            original = JointGenerator(width=2)
            checkpoint = root / "ANCESTOR.pt"
            torch.save({"model": original.state_dict(), "config": original.config}, checkpoint)
            entry = {"label": "fixture", "path": checkpoint.name,
                     "file_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
                     "model_sha256": tensor_digest(original.state_dict()), "width": 2, "mode": "dual"}
            manifest = root / "CHECKPOINTS.json"
            manifest.write_text(json.dumps({"schema": "explicit_integration_fixture", "checkpoints": [entry]}))
            output = root / "run"
            result = run(manifest, source_manifest, source_sha, output, integration=True)
            self.assertEqual(result["population"]["total_episodes"], 396)
            self.assertEqual(result["verification"]["actual_media_files"], 1584)
            self.assertEqual(result["verification"]["failed_requests_retained"], 0)
            self.assertTrue(result["original_model_parameters_unchanged"])
            self.assertEqual(result["generator_or_actor_optimization_updates"], 0)
            frozen = json.loads((output / "FROZEN_BEFORE_CAL.json").read_text())
            self.assertFalse(frozen["CAL_data_constructed"])
            self.assertEqual(frozen["CAL_request_count_at_freeze"], 0)
            self.assertLessEqual((output / "FROZEN_BEFORE_CAL.json").stat().st_mtime_ns,
                                 (output / "CAL_ROWS.jsonl").stat().st_mtime_ns)
            self.assertEqual(len(frozen["global_static"]["statistics"]["fixture"]["candidate_CE"]), 41)
            model = result["models"]["fixture"]
            self.assertIn("innovation_minus_input_history", model["contrasts"])
            self.assertIn("innovation_minus_global_strong_fixed", model["contrasts"])
            self.assertIn("innovation_minus_STOP0", model["contrasts"])
            for view in ("innovation", "input_history"):
                self.assertFalse(model["public_predictions"][view]["private_return_passed_to_predict"])
            with (output / "CAL_ROWS.jsonl").open() as file:
                rows = [json.loads(line) for line in file]
            phases = {row["case"]["phase"] for row in rows}
            self.assertEqual(phases, {"CAL_BRANCH", "CAL_STOP0", "CAL_STRONG_FIXED"})
            self.assertTrue(all(row["full_invocation_return"] <= row["net_with_audit_close"] + 1e-12 for row in rows))
            self.assertFalse(result["deployed_public_query_cost_included"])
            self.assertTrue(result["integration_only"])
        finally:
            if temporary is not None:
                temporary.cleanup()


if __name__ == "__main__":
    unittest.main()
