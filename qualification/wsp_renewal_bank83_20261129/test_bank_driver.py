"""Create-only evidence and failed-input accounting; explicit fakes, no model."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import run_bank83 as driver


def absent(*args):
    raise RuntimeError("No real inputs in this synthetic ownership control")


class DriverControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.output = self.root / "attempt"
        self.protocol = dict(fits=[11, 23, 37, 53, 71],
                             cost={"cpu_seconds_cooperative_cap_per_parent": 120})
        self.modules = (SimpleNamespace(gen_items=absent), SimpleNamespace(WORK={}),
                        None, None, SimpleNamespace(arithmetic_audit={"count": 0}))
        self.argv = ["run_bank83.py", "--inputs", str(self.root / "none"),
            "--pinned", str(self.root / "none"), "--original-protocol", str(self.root / "none"),
            "--output", str(self.output)]

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self):
        with patch.object(driver, "load_modules", return_value=(self.protocol, {}, self.modules)):
            with patch.object(sys, "argv", self.argv), contextlib.redirect_stdout(io.StringIO()):
                driver.main()

    def snapshot(self):
        return {str(p.relative_to(self.output)): p.read_bytes()
                for p in self.output.rglob("*") if p.is_file()}

    def test_existing_attempt_is_never_changed(self):
        self.output.mkdir()
        (self.output / "successful.bin").write_bytes(bytes(range(256)))
        before = self.snapshot()
        with self.assertRaises(FileExistsError):
            self.invoke()
        self.assertEqual(self.snapshot(), before)

    def test_all_failed_readers_keep_cost_and_nonzero_status(self):
        with self.assertRaises(SystemExit) as stopped:
            self.invoke()
        self.assertEqual(stopped.exception.code, 1)
        result = json.loads((self.output / "RESULT.json").read_text())
        self.assertEqual(len(result["parents"]), 5)
        for row in result["parents"].values():
            self.assertEqual(row["status"], "FAILED_OWNED_PARENT_ATTEMPT")
            self.assertEqual(row["work"]["gen_input_reader_calls_attempted"], 1)
            self.assertEqual(row["completed_world_reports"], 0)
            self.assertEqual(row["source_work"], {})
            self.assertGreaterEqual(row["cpu_seconds"], 0)
        self.assertFalse(list(self.output.rglob("*.npz")))
        before = self.snapshot()
        with self.assertRaises(FileExistsError):
            self.invoke()
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
