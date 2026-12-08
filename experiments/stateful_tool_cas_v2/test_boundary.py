import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .boundary import run, worker
from .boundary_io import batches, identity, sha, write


class StageCasBoundaryTests(unittest.TestCase):
    def test_changed_plan_stops_before_any_api_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root / "PLAN.json", {})
            with patch("experiments.stateful_tool_cas_v2.boundary.store.apply_request", side_effect=AssertionError("no API allowed")):
                with self.assertRaisesRegex(ValueError, "plan changed"):
                    worker(root, 1, "0"*64)
            self.assertEqual([p.name for p in root.iterdir()], ["PLAN.json"])

    def test_existing_attempt_cannot_launch_another_process(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("experiments.stateful_tool_cas_v2.boundary.subprocess.Popen", side_effect=AssertionError("no child allowed")):
                with self.assertRaises(FileExistsError):
                    run(Path(directory))

    def test_changed_interleaving_rejected_even_if_attacker_rehashes_plan(self):
        info = dict(deployment_id="public", revision="v2", environment_commitment="a"*64)
        rows = batches(info)
        # Replaying the first rejection would not actually exercise an ABA CAS check.
        rows[4][0] = rows[2][0]
        plan = dict(schema="hepta.stage-cas-boundary-plan.v2", identity=identity(), public_info=info,
            batches=rows, worker_sizes=[3, 1, 2, 1, 5, 4, 1, 6], fault_worker=7, fault_call=17)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write(root / "PLAN.json", plan)
            with patch("experiments.stateful_tool_cas_v2.boundary.store.apply_request", side_effect=AssertionError("no API allowed")):
                with self.assertRaisesRegex(ValueError, "interleaving"):
                    worker(root, 5, sha((root / "PLAN.json").read_bytes()))


if __name__ == "__main__":
    unittest.main()
