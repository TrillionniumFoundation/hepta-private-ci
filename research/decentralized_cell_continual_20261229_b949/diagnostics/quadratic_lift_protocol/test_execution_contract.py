"""Phase-barrier, export and actual bounded child controls; no real model fit."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

from replay_identity import IdentityFailure
from run_diagnostic import SEEDS, preflights_ready
from supervise_diagnostic import artifact_inventory, run_child


class ExecutionControls(unittest.TestCase):
    def test_all_seed_barrier_rejects_partial_failed_or_reordered_receipts(self):
        contexts = [dict(seed=seed, receipt=dict(status="passed")) for seed in SEEDS]
        preflights_ready(contexts)
        for bad in (contexts[:-1], list(reversed(contexts)),
                    contexts[:-1] + [dict(seed=SEEDS[-1], receipt=dict(status="failed"))]):
            with self.assertRaises(IdentityFailure):
                preflights_ready(bad)

    def test_actual_nonzero_child_preserves_partial_output(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            result = run_child([sys.executable, "-c", "print('partial-control-output');raise SystemExit(7)"],
                               root, root, "worker", time.monotonic(), dict(os.environ))
            self.assertFalse(result["accepted"])
            self.assertEqual(result["exit_code"], 7)
            self.assertIn("partial-control-output", (root / "quadratic_worker.stdout.txt").read_text())
            inventory = artifact_inventory(root)
            self.assertEqual(sum(row["present"] for row in inventory["files"]), 2)

    def test_exhausted_deadline_does_not_launch_child(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            marker = root / "not-launched"
            result = run_child([sys.executable, "-c", f"open({str(marker)!r},'w').write('bad')"],
                               root, root, "worker", time.monotonic()-571, dict(os.environ))
            self.assertEqual(result["status"], "supervisor_rejected")
            self.assertFalse(result["accepted"])
            self.assertFalse(marker.exists())
            self.assertNotIn("exit_code", result)

    def test_successful_actual_child_has_resource_and_artifact_receipts(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            result = run_child([sys.executable, "-c", "print('bounded-control-ok')"],
                               root, root, "worker", time.monotonic(), dict(os.environ))
            self.assertTrue(result["accepted"])
            self.assertGreater(result["maximum_reaped_child_rss_bytes"], 0)
            self.assertEqual(result["inherited_affinity"], sorted(os.sched_getaffinity(0)))
            inventory = artifact_inventory(root)
            present = [r for r in inventory["files"] if r["present"]]
            self.assertEqual(inventory["total_bytes_excluding_this_inventory"], sum(r["bytes"] for r in present))


if __name__ == "__main__":
    unittest.main(verbosity=2)
