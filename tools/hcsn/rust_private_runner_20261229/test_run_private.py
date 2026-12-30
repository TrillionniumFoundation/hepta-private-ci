"""Failure-boundary unit tests; no Rust model, dataset or cloud job is run."""

import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

if sys.platform != "linux":
    raise unittest.SkipTest("the private CPU600 runner is explicitly Linux-only")

import run_private as runner


class ElfBoundaryTests(unittest.TestCase):
    def fixture(self, second_type=0, dynamic_tag=0):
        # Structural ELF fixture, deliberately never executed as machine code.
        raw = bytearray(256)
        raw[:7] = b"\x7fELF\x02\x01\x01"
        struct.pack_into("<HHIQQQIHHHHHH", raw, 16, 3, 62, 1, 192, 64, 0, 0, 64, 56, 2, 0, 0, 0)
        struct.pack_into("<IIQQQQQQ", raw, 64, 1, 5, 0, 0, 0, 256, 256, 4096)
        struct.pack_into("<IIQQQQQQ", raw, 120, second_type, 4, 192, 192, 192, 32, 32, 8)
        struct.pack_into("<qQqQ", raw, 192, dynamic_tag, 0, 0, 0)
        return bytes(raw)

    def test_dynamic_dependency_paths_are_rejected(self):
        runner.static_elf(self.fixture())
        for raw in (self.fixture(3), self.fixture(2, 1), self.fixture(2, 0x6FFFFFFE)):
            with self.subTest(raw=raw[120:124]), self.assertRaises(ValueError):
                runner.static_elf(raw)

    def test_truncated_table_and_invalid_entry_are_rejected(self):
        raw = bytearray(self.fixture())
        struct.pack_into("<Q", raw, 24, 1024)
        for bad in (self.fixture()[:130], bytes(raw)):
            with self.assertRaises(ValueError):
                runner.static_elf(bad)


class FailureRetentionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.work = root / "work"
        self.inputs = root / "inputs"
        self.work.mkdir()
        self.inputs.mkdir()
        payloads = {"program.bin": b"unit fixture; not executable", "model.bin": b"unit model bytes", "pendigits.tes": b"unit data bytes"}
        self.config = {"request_id": "unit-fixture-only", "inputs": {}, "outputs": {"results/partial.bin": None}}
        for name, raw in payloads.items():
            (self.inputs / name).write_bytes(raw)
            self.config["inputs"][name] = {"bytes": len(raw), "sha256": runner.digest(raw)}
        self.attestation = root / "attestation.json"
        self.declaration = {"schema": "hepta-colab-private-input-attestation-cpu600-v1",
                            "router_binding": {"task_id": self.config["request_id"]},
                            "all_file_bytes_verified_before_child": True,
                            "files": [{"name": name, **row} for name, row in self.config["inputs"].items()]}
        self.attestation.write_text(json.dumps(self.declaration))
        for patcher in (mock.patch.object(runner.Path, "cwd", return_value=self.work),
                        mock.patch.object(runner, "source_environment", return_value={"unit_fixture": True}),
                        mock.patch.object(runner, "static_elf", return_value={"unit_fixture": True}),
                        mock.patch.dict(os.environ, {"HEPTA_PRIVATE_INPUT_ROOT": str(self.inputs),
                                                     "HEPTA_PRIVATE_INPUT_ATTESTATION": str(self.attestation)})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def result(self):
        return json.loads((self.work / "EXECUTION.json").read_text())

    def test_wrong_task_attestation_never_spawns(self):
        self.declaration["router_binding"]["task_id"] = "different-task"
        self.attestation.write_text(json.dumps(self.declaration))
        with mock.patch.object(runner.subprocess, "Popen") as spawn:
            self.assertEqual(runner.run(self.config), 1)
            spawn.assert_not_called()
        result = self.result()
        self.assertEqual((result["state"], result["program_started"]), ("failed", False))
        self.assertFalse((self.work / "results/partial.bin").exists())

    def test_same_length_input_change_never_spawns(self):
        raw = (self.inputs / "model.bin").read_bytes()
        (self.inputs / "model.bin").write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        with mock.patch.object(runner.subprocess, "Popen") as spawn:
            self.assertEqual(runner.run(self.config), 1)
            spawn.assert_not_called()
        self.assertFalse(self.result()["program_started"])

    def test_spawn_error_is_not_reported_as_program_started(self):
        with mock.patch.object(runner.subprocess, "Popen", side_effect=OSError("unit fixture spawn failure")) as spawn:
            self.assertEqual(runner.run(self.config), 1)
            spawn.assert_called_once()
        result = self.result()
        self.assertEqual((result["program_started"], result["returncode"], result["error"]["type"]), (False, None, "OSError"))

    def test_nonzero_exit_preserves_partial_original_bytes(self):
        partial = self.work / "results/partial.bin"
        partial.parent.mkdir()
        original = b"unit partial output\x00\xff"
        partial.write_bytes(original)
        with mock.patch.object(runner.subprocess, "Popen") as spawn:
            child = spawn.return_value.__enter__.return_value
            child.pid = 123
            child.wait.return_value = 7
            self.assertEqual(runner.run(self.config), 1)
            spawn.assert_called_once()
        result = self.result()
        self.assertEqual((result["state"], result["program_started"], result["returncode"]), ("failed", True, 7))
        self.assertEqual(partial.read_bytes(), original)
        self.assertEqual(result["observed_files_including_partial_outputs"]["results/partial.bin"],
                         {"bytes": len(original), "sha256": runner.digest(original)})

    def test_timeout_records_stop_and_does_not_retry(self):
        with mock.patch.object(runner.subprocess, "Popen") as spawn:
            child = spawn.return_value.__enter__.return_value
            child.pid = 123
            child.wait.side_effect = [runner.subprocess.TimeoutExpired("unit fixture", 540), -9]
            self.assertEqual(runner.run(self.config), 1)
            spawn.assert_called_once()
            child.kill.assert_called_once()
        result = self.result()
        self.assertEqual((result["state"], result["program_timeout"], result["returncode"]), ("failed", True, -9))
        self.assertFalse((self.work / "results/partial.bin").exists())


if __name__ == "__main__":
    unittest.main()
