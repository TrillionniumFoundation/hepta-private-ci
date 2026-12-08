"""Bounded source and create-only run preflight; no worker or actual tool operation."""

import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from .common import sha
from .loop_run import run, source_archive


class RunPreflightTests(unittest.TestCase):
    def test_complete_frozen_source_archive_roundtrip(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            info = source_archive(root)
            raw = (root / "FROZEN-SOURCES.zip").read_bytes()
            self.assertEqual((len(raw), sha(raw)), (info["bytes"], info["sha256"]))
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertEqual(set(archive.namelist()), {r["path"] for r in info["files"]})
                for row in info["files"]:
                    actual = archive.read(row["path"])
                    self.assertEqual((len(actual), sha(actual)), (row["bytes"], row["sha256"]))

    def test_existing_run_fails_before_any_tool_or_worker(self):
        with tempfile.TemporaryDirectory() as name:
            with patch("experiments.stateful_tool_loop_v2.loop_run.launch_owner") as launch:
                with self.assertRaises(FileExistsError):
                    run(Path(name))
                launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
