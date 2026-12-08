#!/usr/bin/python3
"""Exercise real child environments without invoking images or registry operations."""

import os
from pathlib import Path
import platform
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import prepare_baseline
from common import Evidence
import image_prepare

CHILD = [sys.executable, "-c", "import os; print(os.environ['GIT_NO_LAZY_FETCH'])"]


class SubprocessEnvironmentTests(unittest.TestCase):
    def test_build_child_cannot_enable_lazy_fetch_through_override(self):
        arch = {"x86_64": "amd64", "aarch64": "arm64"}[platform.machine()]
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"GIT_NO_LAZY_FETCH": "0"}):
                attempt = build.Attempt(arch, Path(directory) / "evidence")
                self.assertEqual(
                    attempt.run(CHILD, environment={"GIT_NO_LAZY_FETCH": "0"}), b"1\n"
                )

    def test_legacy_command_cannot_enable_lazy_fetch_through_override(self):
        with tempfile.TemporaryDirectory() as directory:
            evidence = object.__new__(Evidence)
            evidence.root = Path(directory)
            evidence.logs = []
            evidence.state = {}
            evidence.deadline = time.monotonic() + 60
            with patch.dict(os.environ, {"GIT_NO_LAZY_FETCH": "0"}):
                self.assertEqual(
                    evidence.command(CHILD, environment={"GIT_NO_LAZY_FETCH": "0"}),
                    b"1\n",
                )

    def test_baseline_preparation_child_disables_lazy_fetch(self):
        with (
            patch.dict(os.environ, {"GIT_NO_LAZY_FETCH": "0"}),
            patch.object(prepare_baseline, "LOGS", []),
        ):
            self.assertEqual(prepare_baseline.command(CHILD), b"1\n")

    def test_legacy_preparation_child_disables_lazy_fetch(self):
        with (
            patch.dict(os.environ, {"GIT_NO_LAZY_FETCH": "0"}),
            patch.object(image_prepare, "DEADLINE", time.monotonic() + 60),
            patch.object(image_prepare, "LOGS", []),
        ):
            completed = image_prepare.command(CHILD)
            self.assertEqual(completed.returncode, 0)
            self.assertEqual(completed.stdout, b"1\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
