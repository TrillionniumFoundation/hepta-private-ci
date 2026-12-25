"""Fail-closed input tests for the public-source Q30 successor."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import verify

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "hia_q30_boundary_20261222"


class SuccessorTests(unittest.TestCase):
    cases = []

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="q30-successor-tests-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.binding = self.root / "PUBLIC_BINDING.json"
        self.binding.write_bytes((HERE / "PUBLIC_BINDING.json").read_bytes())
        manifest = json.loads(self.binding.read_bytes())
        for relative in list(manifest["files"]) + ["NATIVE_BINDING.json"]:
            target = self.source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / relative, target)

    def test_public_source_accepted(self):
        _, snapshot = verify.validate(self.source, self.binding)
        self.assertEqual(len(snapshot), 12)
        self.cases.append("public_source_accepted")

    def test_each_source_tamper_rejected(self):
        manifest = json.loads(self.binding.read_bytes())
        for relative in list(manifest["files"]) + ["NATIVE_BINDING.json"]:
            with self.subTest(relative=relative):
                path = self.source / relative
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    verify.validate(self.source, self.binding)
                path.write_bytes(original)
                self.cases.append("tamper:" + relative)

    def test_provenance_edits_rejected(self):
        original = self.binding.read_bytes()
        for change in ("old_receipt", "issuer_uri", "missing_image", "duplicate_schema"):
            with self.subTest(change=change):
                record = json.loads(original)
                if change == "old_receipt":
                    record["files"]["receipts/BUILD_RECEIPT.json"] = record[
                        "predecessor"]["recorded_build_receipt_sha256"]
                elif change == "issuer_uri":
                    record["native_artifact"] = {"uri": "hia://unissued-successor"}
                elif change == "missing_image":
                    del record["files"]["native/program.so"]
                else:
                    self.binding.write_bytes(original[:-2] + b', "schema": "duplicate"}\n')
                if change != "duplicate_schema":
                    self.binding.write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    verify.validate(self.source, self.binding)
                self.binding.write_bytes(original)
                self.cases.append("provenance:" + change)

    def test_symlink_and_hardlink_rejected(self):
        path = self.source / "native/program.so"
        retained = self.root / "retained.so"
        path.rename(retained)
        path.symlink_to(retained)
        with self.assertRaises((ValueError, OSError)):
            verify.validate(self.source, self.binding)
        path.unlink()
        os.link(retained, path)
        with self.assertRaises(ValueError):
            verify.validate(self.source, self.binding)
        self.cases.extend(["symlink_image", "hardlink_image"])

    def test_legacy_binding_still_rejected_before_execution(self):
        out = self.root / "legacy-result"
        result = subprocess.run(
            [sys.executable, "-B", str(self.source / "qualify_native.py"),
             "--directory", str(self.source), "--binding",
             str(self.source / "NATIVE_BINDING.json"), "--out", str(out)],
            capture_output=True, text=True, timeout=10,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("frozen byte identity mismatch: receipts/BUILD_RECEIPT.json", result.stderr)
        self.assertFalse(out.exists())
        self.cases.append("legacy_rejected_before_output_creation")


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(SuccessorTests))
    print(json.dumps({"schema": "hepta.hcsn.q30.public-successor-tests.v1",
                      "passed": result.wasSuccessful(), "tests_run": result.testsRun,
                      "cases": SuccessorTests.cases}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
