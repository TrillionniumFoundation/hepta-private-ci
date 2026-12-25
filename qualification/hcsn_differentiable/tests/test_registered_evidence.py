"""Controls for registered historical storage without weakening raw evidence."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from qualification.hcsn_differentiable.audit_evidence_chain import check_chain
from qualification.hcsn_differentiable.evidence_chain import verify_evidence
from qualification.hcsn_differentiable.registered_evidence import (
    READER_PATH,
    RegisteredEvidence,
)


class RegisteredEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_root = Path(__file__).resolve().parents[3]
        source = RegisteredEvidence(cls.original_root)
        if not source._load():
            raise AssertionError("the registered current reader is required")
        cls.source_reader = source.reader
        cls.relative = (
            "qualification/hcsn_differentiable/evidence/"
            "localization-v2-20261108/math/repair-v2/REPAIR.md"
        )
        cls.entry = source.index[cls.relative]
        cls.original = source.reader.read_verified(
            cls.original_root,
            cls.relative,
            cls.entry["original_bytes"],
            cls.entry["original_sha256"],
            index=source.index,
        )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for relative in (
            READER_PATH,
            *self.source_reader.INDEX_SHA256,
            self.entry["stored_path"],
            self.relative,
        ):
            output = self.root / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.original_root / relative, output)
        self.raw = self.root / self.relative
        self.active_bytes = self.raw.read_bytes()
        self.archive = self.root / self.entry["stored_path"]

    def read(self, reader=None):
        return (reader or RegisteredEvidence(self.root)).read(
            self.relative,
            self.entry["original_bytes"],
            self.entry["original_sha256"],
        )

    def test_approved_active_view_and_original_keep_separate_identities(self):
        reader = RegisteredEvidence(self.root)
        original, observed = self.read(reader)
        self.assertEqual(original, self.original)
        self.assertEqual(observed["original"]["sha256"], self.entry["original_sha256"])
        self.assertEqual(observed["storage"]["sha256"], self.entry["stored_sha256"])
        self.assertEqual(observed["storage"]["encoding"], "gzip")
        self.assertEqual(
            observed["active_view"]["sha256"],
            hashlib.sha256(self.active_bytes).hexdigest(),
        )
        self.assertNotEqual(observed["original"]["sha256"], observed["active_view"]["sha256"])
        reader.verify_unchanged()
        self.assertEqual(self.raw.read_bytes(), self.active_bytes)

    def test_missing_registered_raw_is_verified_without_materializing_it(self):
        self.raw.unlink()
        reader = RegisteredEvidence(self.root)
        original, observed = self.read(reader)
        self.assertEqual(original, self.original)
        self.assertIsNone(observed["active_view"])
        reader.verify_unchanged()
        self.assertFalse(self.raw.exists())

    def test_exact_original_raw_remains_the_selected_storage(self):
        self.raw.write_bytes(self.original)
        reader = RegisteredEvidence(self.root)
        original, observed = self.read(reader)
        self.assertEqual(original, self.original)
        self.assertEqual(observed["storage"]["encoding"], "raw")
        self.assertEqual(observed["storage"]["path"], self.relative)
        self.assertIsNone(observed["active_view"])
        reader.verify_unchanged()

    def test_unapproved_or_modified_raw_cannot_be_masked_by_valid_archive(self):
        for corrupt in (b"unapproved raw", self.active_bytes + b"\n\n"):
            with self.subTest(corrupt=hashlib.sha256(corrupt).hexdigest()):
                self.raw.write_bytes(corrupt)
                with self.assertRaises(ValueError):
                    self.read()

    def test_original_declaration_must_match_registered_size_and_digest(self):
        reader = RegisteredEvidence(self.root)
        with self.assertRaises(ValueError):
            reader.read(self.relative, self.entry["original_bytes"] + 1, self.entry["original_sha256"])
        with self.assertRaises(ValueError):
            reader.read(self.relative, self.entry["original_bytes"], "0" * 64)

    def test_corrupted_and_truncated_archive_cannot_supply_original_bytes(self):
        original = self.archive.read_bytes()
        for corrupt in (original[:-1], bytes([original[0] ^ 1]) + original[1:]):
            with self.subTest(size=len(corrupt)):
                self.archive.write_bytes(corrupt)
                with self.assertRaises(ValueError):
                    self.read()

    def test_unregistered_raw_never_uses_a_sibling_gzip(self):
        relative = "unregistered.txt"
        (self.root / (relative + ".evidence.gz")).write_bytes(self.archive.read_bytes())
        reader = RegisteredEvidence(self.root)
        self.assertIsNone(reader.read(relative, self.entry["original_bytes"], self.entry["original_sha256"]))
        self.assertIsNone(reader.resolve_link(relative))
        self.assertEqual(reader.records, {})

    def test_modified_fixed_inventory_is_rejected(self):
        relative = next(iter(self.source_reader.INDEX_SHA256))
        path = self.root / relative
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            self.read()

    def test_unapproved_reader_is_rejected_before_execution(self):
        path = self.root / READER_PATH
        path.write_text('raise AssertionError("unapproved reader must not execute")\n')
        with self.assertRaises(ValueError):
            self.read()

    def test_symlink_and_hardlink_raw_are_rejected(self):
        self.raw.unlink()
        destination = self.root / "raw-target"
        destination.write_bytes(self.original)
        self.raw.symlink_to(destination)
        with self.assertRaises(ValueError):
            self.read()
        self.raw.unlink()
        os.link(destination, self.raw)
        with self.assertRaises(ValueError):
            self.read()

    def test_active_view_mutation_after_read_fails_final_recheck(self):
        reader = RegisteredEvidence(self.root)
        self.read(reader)
        self.raw.write_bytes(self.active_bytes + b"\n\n")
        with self.assertRaises(ValueError):
            reader.verify_unchanged()

    def test_registered_manifest_and_link_validate_original_then_reject_tamper(self):
        manifest = self.raw.parent / "MANIFEST.json"
        manifest.write_text(json.dumps({"files": {"REPAIR.md": {
            "bytes": self.entry["original_bytes"],
            "sha256": self.entry["original_sha256"],
        }}}))
        document = self.raw.parent / "README.md"
        document.write_text("[retained](REPAIR.md)\n")
        report = verify_evidence(self.root, [manifest], [document])
        self.assertTrue(report["passed"], report["errors"])
        self.assertEqual(
            report["verified_files"][self.relative]["sha256"],
            self.entry["original_sha256"],
        )
        self.assertEqual(report["registered_evidence"][self.relative]["active_view"]["bytes"], len(self.active_bytes))
        self.raw.unlink()
        report = verify_evidence(self.root, [manifest], [document])
        self.assertTrue(report["passed"], report["errors"])
        self.assertEqual(report["relative_links"][0]["resolved"], self.entry["stored_path"])
        self.raw.write_bytes(b"corrupt existing raw")
        report = verify_evidence(self.root, [manifest], [document])
        self.assertFalse(report["passed"])
        self.assertTrue(report["errors"])

    def test_ledger_and_registered_missing_link_keep_hold_and_bound_count(self):
        artifact = self.root / "ordinary.txt"
        artifact.write_bytes(b"ordinary exact bytes")
        current = self.root / "qualification/hcsn_differentiable/CURRENT.md"
        current.parent.mkdir(parents=True, exist_ok=True)
        link = Path(self.relative).relative_to(current.parent.relative_to(self.root))
        current.write_text(f"[retained]({link.as_posix()})\n")
        ledger = {
            "schema": "hcsn-evidence-chain-v1",
            "bound_files": [{
                "id": "ordinary",
                "path": "ordinary.txt",
                "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
            }],
            "holds": [{"id": "unrun", "reason": "Original scientific qualification remains absent"}],
        }
        self.raw.unlink()
        report = check_chain(self.root, ledger)
        self.assertEqual(report["status"], "HOLD")
        self.assertFalse(report["scientific_admission"])
        self.assertEqual(len(report["bound_artifacts"]), 1)
        self.assertEqual(report["open_holds"], ledger["holds"])
        self.assertIn(self.relative, report["registered_evidence"])
        ledger["bound_files"] = [{
            "id": "historical",
            "path": self.relative,
            "sha256": self.entry["original_sha256"],
        }]
        report = check_chain(self.root, ledger)
        self.assertEqual(report["bound_artifacts"][0]["bytes"], len(self.original))
        self.assertEqual(report["status"], "HOLD")
        self.assertFalse(self.raw.exists())


if __name__ == "__main__":
    unittest.main()
