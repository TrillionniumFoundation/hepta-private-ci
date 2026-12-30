#!/usr/bin/env python3
"""Fail-closed discovery of the complete historical timestamp-validation source."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "hia/tests/fixtures/timestamp_validation"
REVISION = "2a2bdb714d2f6b261f022053ebd83367c81f0760"
sys.path.insert(0, str(ROOT / "hia"))
spec = importlib.util.spec_from_file_location("timestamp_validation_discovery_validator", ROOT / "hia/validate.py")
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

class HistoricalTimestampValidationDiscovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hia-timestamp-validation-discovery-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        tests = self.root / "hia/tests"
        tests.mkdir(parents=True)
        (tests / "test_responses_dispatch_abi.py").write_text(
            'ORIGINAL = "' + "1" * 40 + '"\n'
            'OWNER = "codex-rs/original.rs"\n'
            'OWNER_SHA = "' + "2" * 64 + '"\n'
        )
        self.frozen = tests / "fixtures/timestamp_validation"
        self.select(["timestamp_validation"])

    def select(self, modules):
        (self.root / "hia/toolchain.json").write_text(json.dumps({
            "schema": "codex.hia.toolchain.v1", "modules": modules,
        }))

    def retain(self):
        shutil.copytree(FIXTURE, self.frozen)

    def discover(self):
        return validator.git_oracles(self.root)

    def test_complete_31_sources_are_required(self):
        self.retain()
        rows = self.discover()
        actual = [row for row in rows if row["revision"] == REVISION]
        expected = json.loads((FIXTURE / "originals.json").read_bytes())["files"]
        self.assertEqual(len(rows), 32)
        self.assertEqual(len(actual), 31)
        self.assertEqual(
            {(row["path"], row["bytes"], row["sha256"], row["git_blob"]) for row in actual},
            {(row["source_path"], row["bytes"], row["sha256"], row["git_blob"]) for row in expected},
        )
        self.assertTrue(all(row["ancestor"] is True for row in actual))

    def test_selected_module_cannot_omit_all_fixtures(self):
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_present_fixture_directory_cannot_omit_manifest(self):
        self.retain()
        (self.frozen / "originals.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_present_kernel_cannot_omit_manifest(self):
        self.select(["network_host"])
        (self.root / "hia/timestamp_validation.hepta").write_text("selected component\n")
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_broken_kernel_symlink_still_requires_manifest(self):
        self.select(["network_host"])
        (self.root / "hia/timestamp_validation.hepta").symlink_to("missing-source.hepta")
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_unselected_absent_component_keeps_previous_discovery(self):
        self.select(["network_host"])
        rows = self.discover()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["revision"], "1" * 40)

    def test_changed_retained_original_is_rejected(self):
        self.retain()
        p = self.frozen / "originals/codex-rs/utils/time/src/lib.rs.txt"
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "retained source differs"):
            self.discover()

    def test_changed_manifest_is_rejected(self):
        self.retain()
        p = self.frozen / "originals.json"
        value = json.loads(p.read_bytes())
        value["file_count"] = 30
        p.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "source manifest differs"):
            self.discover()

    def test_changed_commit_object_is_rejected(self):
        self.retain()
        p = self.frozen / "original-commit.raw"
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "commit object differs"):
            self.discover()

    def test_malformed_selection_is_rejected(self):
        for modules in ([], ["timestamp_validation", "timestamp_validation"], [True], "timestamp_validation"):
            with self.subTest(modules=modules):
                self.select(modules)
                with self.assertRaisesRegex(ValueError, "selected module inventory"):
                    self.discover()


class PythonQualificationMode(unittest.TestCase):
    ENTRIES = ("hia/validate.py",) + tuple(
        f"hia/tests/{entry}.py"
        for family in ("timestamp_validation", "timestamp_deadline",
                       "model_cache_freshness", "model_metadata_lookup",
                       "timestamp_arithmetic", "timestamp_epoch",
                       "timestamp_format", "timestamp_calendar")
        for entry in (f"{family}_common", f"{family}_raw", f"test_{family}_abi")
    )

    def test_entries_reject_optimized_python_before_qualification(self):
        message = "HIA qualification requires Python assertions"
        for entry in self.ENTRIES:
            for flags, optimization in ((["-O"], None), ([], "1"), ([], "2")):
                with self.subTest(entry=entry, flags=flags, optimization=optimization):
                    environment = os.environ.copy()
                    environment.pop("PYTHONOPTIMIZE", None)
                    if optimization is not None:
                        environment["PYTHONOPTIMIZE"] = optimization
                    result = subprocess.run(
                        [sys.executable, *flags, "-B", str(ROOT / entry)],
                        cwd=ROOT,
                        env=environment,
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=30,
                    )
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("RuntimeError: " + message, result.stderr)

    def test_entries_import_with_normal_python(self):
        environment = os.environ.copy()
        environment.pop("PYTHONOPTIMIZE", None)
        source = "import runpy, sys\nsys.path[:0] = sys.argv[2:]\nrunpy.run_path(sys.argv[1], run_name='hia_mode_probe')\n"
        for entry in self.ENTRIES:
            with self.subTest(entry=entry):
                result = subprocess.run(
                    [sys.executable, "-B", "-c", source, str(ROOT / entry),
                     str(ROOT / "hia/tests"), str(ROOT / "hia")],
                    cwd=ROOT,
                    env=environment,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "")

    def test_normal_python_keeps_original_frame_validation(self):
        environment = os.environ.copy()
        environment.pop("PYTHONOPTIMIZE", None)
        source = r'''
from pathlib import Path
import struct
import sys
import tempfile
sys.path.insert(0, sys.argv[1])
from timestamp_validation_raw import reference_cases
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    inputs, answers = root / "inputs.tsv", root / "answers.bin"
    inputs.write_text("present-0\t0\t0\nabsent-1\t0\t2000000000\n")
    answers.write_bytes(struct.pack("<6Q", 1, 1, 0, 0, 0, 0)
                        + struct.pack("<6Q", 1, 0, 0, 0, 0, 2000000000))
    values, kinds = reference_cases(inputs, answers)
    if len(values) != 2 or kinds != {1: 1, 0: 1}:
        raise RuntimeError("valid original frames were not preserved")
    answers.write_bytes(struct.pack("<6Q", 999, 1, 0, 0, 7, 8)
                        + struct.pack("<6Q", 999, 0, 123, 456, 7, 8))
    try:
        reference_cases(inputs, answers)
    except AssertionError:
        print("normal original-frame validation preserved")
    else:
        raise RuntimeError("malformed original frames were accepted")
'''
        result = subprocess.run(
            [sys.executable, "-B", "-c", source, str(ROOT / "hia/tests")],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "normal original-frame validation preserved\n")
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
