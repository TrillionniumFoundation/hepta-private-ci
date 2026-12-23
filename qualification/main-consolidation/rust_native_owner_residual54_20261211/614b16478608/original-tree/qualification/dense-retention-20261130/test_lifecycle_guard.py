"""Exercise the closed study's I/O boundary without native or model execution."""

import argparse
import contextlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

RUNNER = Path(__file__).with_name("run_ci.py").resolve()
REPO = RUNNER.parents[2]
RUN = runpy.run_path(str(RUNNER))["run"]


class ClosedStudyGuard(unittest.TestCase):
    def test_refuses_before_project_reads_network_or_child_commands(self):
        original_read = Path.read_bytes

        def read_output_only(path):
            if path.resolve().is_relative_to(REPO):
                raise AssertionError("project bytes read before consumed-study refusal")
            return original_read(path)

        with tempfile.TemporaryDirectory() as parent:
            output = Path(parent) / "refusal"
            with patch.object(Path, "read_bytes", read_output_only), \
                    patch("subprocess.run", side_effect=AssertionError("child command")), \
                    patch("subprocess.check_output", side_effect=AssertionError("Git command")), \
                    patch("urllib.request.urlopen", side_effect=AssertionError("dataset download")), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    RUN(argparse.Namespace(output=output, mode="study"))
            self.assertEqual(raised.exception.code, 3)
            self.assertEqual({p.name for p in output.iterdir()}, {"REFUSAL.json", "MANIFEST.json"})
            refusal = json.loads((output / "REFUSAL.json").read_bytes())
            self.assertIsNone(refusal["candidate_gate_passed"])
            self.assertFalse(refusal["scientific_study_executed"])

    def test_existing_evidence_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as parent:
            output = Path(parent)
            marker = output / "prior-evidence"
            marker.write_bytes(b"retain original evidence")
            with self.assertRaises(FileExistsError):
                RUN(argparse.Namespace(output=output, mode="study"))
            self.assertEqual(marker.read_bytes(), b"retain original evidence")
            self.assertEqual(list(output.iterdir()), [marker])

    def test_repository_output_is_refused_before_creation(self):
        output = REPO / "qualification" / "consumed-study-must-not-be-created"
        self.assertFalse(output.exists())
        with self.assertRaises(ValueError):
            RUN(argparse.Namespace(output=output, mode="study"))
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
