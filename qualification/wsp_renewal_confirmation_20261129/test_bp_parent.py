"""Owned-attempt and pretraining-seal controls; no model or gradient execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import bp_parent


class ParentBoundaryTests(unittest.TestCase):
    def args(self, root):
        protocol = bp_parent.ROOT / "BASELINE_EXECUTION_PROTOCOL.json"
        budget = root / "budgets.json"
        budget.write_text(json.dumps(dict(
            execution_protocol_sha256=hashlib.sha256(protocol.read_bytes()).hexdigest(),
            parents={"11": {"allowance_seconds": 1.75}})))
        return argparse.Namespace(inputs=root / "unopened_inputs", pinned=root / "unopened_source",
            original_protocol=root / "unopened_protocol", budgets=budget,
            budgets_sha=hashlib.sha256(budget.read_bytes()).hexdigest(),
            fit=11, output=root / "attempt")

    def test_existing_attempt_is_not_mutated_even_by_failure_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = self.args(root)
            args.output.mkdir()
            sentinel = args.output / "unchanged"
            sentinel.write_bytes(b"earlier evidence")
            env = {key: "1" for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
                "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
            with patch.dict(os.environ, env):
                with self.assertRaises(FileExistsError):
                    bp_parent.main(args)
            self.assertEqual(sentinel.read_bytes(), b"earlier evidence")
            self.assertEqual(sorted(p.name for p in args.output.iterdir()), ["unchanged"])

    def test_changed_allowance_receipt_fails_before_parent_directory_or_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = self.args(Path(temporary))
            args.budgets.write_text("{}")
            with self.assertRaisesRegex(ValueError, "allowance seal"):
                bp_parent.main(args)
            self.assertFalse(args.output.exists())


if __name__ == "__main__":
    unittest.main()
