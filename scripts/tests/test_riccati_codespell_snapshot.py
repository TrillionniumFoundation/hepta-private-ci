"""Exercise the frozen review with the pinned CLI and real retained source bytes."""

import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from scripts import hepta_codespell_guard as guard

# The command module also runs as a file in CI, where scripts is the import root.
with mock.patch.dict(sys.modules, {"hepta_codespell_guard": guard}):
    from scripts import check_riccati_codespell_snapshot as snapshot


class FrozenReviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.root = self.parent / "repository"
        self.root.mkdir()
        self.report = "tools/hcsn/feasible_target_control_20261227/RESULT.md"
        word = chr(110) + chr(100)
        self.original = (word + " " + word + "\n").encode()
        self.current = b"Current report has corrected text.\n"
        path = self.root / self.report
        path.parent.mkdir(parents=True)
        path.write_bytes(self.current)
        sources = {
            ".codespellrc": b"[codespell]\ncheck-hidden = true\n",
            ".codespellignore": b"",
            self.report: self.original,
        }
        pin = lambda raw: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        manifest = {
            "schema": guard.SCHEMA,
            "tool_version": guard.VERSION,
            "absent_configs": ["pyproject.toml", "setup.cfg"],
            "config_pins": {
                name: pin(sources[name])
                for name in (".codespellrc", ".codespellignore")
            },
            "diagnostic_count": 2,
            "files": [
                {
                    "path": self.report,
                    **pin(self.original),
                    "diagnostics": [[1, word, "and, 2" + word, 2]],
                }
            ],
        }
        raw = json.dumps(manifest, ensure_ascii=True)
        raw = "".join(f"\\u{ord(char):04x}" if char.isalpha() else char for char in raw)
        manifest_path = self.root / guard.MANIFEST
        manifest_path.parent.mkdir(parents=True)
        manifest_path.write_text(raw, encoding="utf-8")
        self.digest = hashlib.sha256(raw.encode()).hexdigest()
        self.packet = {
            "schema": snapshot.FROZEN_SCHEMA,
            "inputs": {
                name: base64.b64encode(value).decode()
                for name, value in sources.items()
            },
        }
        self.packet_path = self.root / snapshot.FROZEN_INPUTS
        self.packet_path.parent.mkdir(parents=True)
        self.save_packet()
        self.executable = Path(sys.executable).with_name("codespell")
        self.assertTrue(self.executable.is_file(), "install exactly codespell==2.4.3")

    def save_packet(self):
        self.packet_path.write_text(json.dumps(self.packet), encoding="utf-8")

    def invoke(self):
        with mock.patch.object(snapshot, "EXPECTED_MANIFEST_SHA256", self.digest):
            return snapshot.run_snapshot(
                self.root, self.parent / "audit", str(self.executable)
            )

    def test_original_input_is_executed_without_replacing_current_report(self):
        result = self.invoke()
        self.assertTrue(result["complete"], result)
        self.assertFalse(result["current_repository_scan_replaced"])
        self.assertEqual(result["native"]["native_scan"]["returncode"], 65)
        self.assertEqual(result["native"]["findings"]["diagnostic_count"], 2)
        self.assertEqual(result["input_checks"], ["before", "after"])
        self.assertEqual((self.root / self.report).read_bytes(), self.current)
        self.assertIn(
            self.report.encode(),
            (self.parent / "audit/native/scan.stdout").read_bytes(),
        )

    def test_changed_original_bytes_reject_before_any_native_command(self):
        self.packet["inputs"][self.report] = base64.b64encode(self.current).decode()
        self.save_packet()
        result = self.invoke()
        self.assertFalse(result["complete"])
        self.assertIn("frozen input bytes changed", result["error"]["message"])
        self.assertFalse((self.parent / "audit/native/version.stdout").exists())
        self.assertEqual((self.root / self.report).read_bytes(), self.current)

    def test_source_mutation_after_real_scan_does_not_report_completion(self):
        original_run = guard.run

        def run_and_change(*args, **kwargs):
            native = original_run(*args, **kwargs)
            with self.packet_path.open("ab") as stream:
                stream.write(b"\n")
            return native

        with mock.patch.object(guard, "run", side_effect=run_and_change):
            result = self.invoke()
        self.assertTrue(result["native"]["complete"])
        self.assertFalse(result["complete"])
        self.assertIn("source changed during frozen review", result["error"]["message"])
        self.assertEqual(result["input_checks"], ["before"])
        self.assertEqual((self.root / self.report).read_bytes(), self.current)


if __name__ == "__main__":
    unittest.main()
