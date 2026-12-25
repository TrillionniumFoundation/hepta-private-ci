"""New materialization boundary regressions; original Reader tests remain separate."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import hepta_sngr_reader_eval as reader
import hepta_sngr_source_fixture as fixture

ROOT = Path(__file__).resolve().parents[1]


class SourceFixtureTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.repo = self.directory / "repo"
        self.repo.mkdir()
        self.output = self.directory / "fixture"
        manifest = json.loads((ROOT / fixture.MANIFEST).read_bytes())
        self.carrier = manifest["files"][0]["retained_path"]
        paths = [fixture.MANIFEST, *fixture.READER_FILES]
        paths.extend(row["retained_path"] for row in manifest["files"])
        for relative in paths:
            target = self.repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())

    def test_complete_original_fixture_keeps_production_verifier(self):
        result = fixture.materialize(self.repo, self.output)
        self.assertEqual(len(result["files"]), 8)
        self.assertEqual(result["source_commit"], fixture.SOURCE_COMMIT)
        self.assertTrue(result["historical_source_fixture"])
        self.assertFalse(result["current_document_qualification"])
        corpus = reader.load_cases(self.output / "scripts/hepta_sngr_reader_cases.json")
        self.assertEqual(len(reader.verify_checkout(corpus, self.output)), 6)
        self.assertEqual(len(corpus["tasks"]), 16)
        for row in result["files"]:
            self.assertEqual(
                hashlib.sha256((self.output / row["path"]).read_bytes()).hexdigest(),
                row["sha256"],
            )

    def test_changed_retained_document_is_rejected_before_output(self):
        target = self.repo / self.carrier
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaisesRegex(fixture.SourceFixtureError, "digest mismatch"):
            fixture.materialize(self.repo, self.output)
        self.assertFalse(self.output.exists())

    def test_changed_manifest_is_rejected_before_output(self):
        target = self.repo / fixture.MANIFEST
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaisesRegex(fixture.SourceFixtureError, "digest mismatch"):
            fixture.materialize(self.repo, self.output)
        self.assertFalse(self.output.exists())

    def test_changed_evaluator_is_rejected_before_output(self):
        target = self.repo / "scripts/hepta_sngr_reader_eval.py"
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaisesRegex(fixture.SourceFixtureError, "digest mismatch"):
            fixture.materialize(self.repo, self.output)
        self.assertFalse(self.output.exists())

    def test_changed_cases_are_rejected_before_output(self):
        target = self.repo / "scripts/hepta_sngr_reader_cases.json"
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaisesRegex(fixture.SourceFixtureError, "digest mismatch"):
            fixture.materialize(self.repo, self.output)
        self.assertFalse(self.output.exists())

    def test_symlinked_source_file_is_rejected(self):
        target = self.repo / self.carrier
        other = self.directory / "same-original"
        other.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(other)
        with self.assertRaisesRegex(fixture.SourceFixtureError, "symlinked"):
            fixture.materialize(self.repo, self.output)
        self.assertFalse(self.output.exists())

    def test_symlinked_source_directory_is_rejected(self):
        archive = self.repo / "archive"
        other = self.directory / "same-archive"
        archive.rename(other)
        archive.symlink_to(other, target_is_directory=True)
        with self.assertRaisesRegex(fixture.SourceFixtureError, "symlinked"):
            fixture.materialize(self.repo, self.output)
        self.assertFalse(self.output.exists())

    def test_existing_destination_is_preserved_and_rejected(self):
        self.output.mkdir()
        marker = self.output / "existing"
        marker.write_bytes(b"original existing bytes")
        with self.assertRaisesRegex(fixture.SourceFixtureError, "already exists"):
            fixture.materialize(self.repo, self.output)
        self.assertEqual(marker.read_bytes(), b"original existing bytes")

    def test_output_inside_checkout_is_rejected_without_mutation(self):
        target = self.repo / "new-fixture"
        with self.assertRaisesRegex(fixture.SourceFixtureError, "outside"):
            fixture.materialize(self.repo, target)
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
