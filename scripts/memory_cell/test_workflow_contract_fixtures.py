"""Real-file controls for the finite retired workflow fixture boundary."""

import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from workflow_contract_fixtures import (
    CARRIER,
    HISTORICAL,
    MAX_INPUT_BYTES,
    STRICT_SOURCE_INPUTS,
    STRICT_WORKFLOW,
    WorkflowFixtureError,
    historical_workflow_path,
    strict_source_snapshot,
)


ROOT = Path(__file__).resolve().parents[2]
ACTIVE_MANUAL = (
    ".github/workflows/hepta-memory-pretrained-projection.yml",
    ".github/workflows/hepta-memory-smol-source-pilot.yml",
    ".github/workflows/hepta-memory-source-preflight.yml",
    ".github/workflows/hepta-memory-write-experiment.yml",
)


class WorkflowContractFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mc-wf-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for relative in HISTORICAL:
            source = ROOT / CARRIER / relative
            target = self.root / CARRIER / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        for relative in STRICT_SOURCE_INPUTS:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())

    def test_exact_retained_inputs_are_real_files_and_not_active(self):
        for relative, digest in HISTORICAL.items():
            with self.subTest(relative=relative):
                selected = historical_workflow_path(self.root, relative)
                self.assertTrue(selected.is_file())
                self.assertFalse((self.root / relative).exists())
                self.assertEqual(
                    hashlib.sha256(selected.read_bytes()).hexdigest(), digest
                )

    def test_manual_inputs_remain_live_and_never_use_archive_fallback(self):
        for relative in ACTIVE_MANUAL:
            with self.subTest(relative=relative):
                self.assertTrue((ROOT / relative).is_file())
                source = (ROOT / relative).read_text()
                self.assertIn("  workflow_dispatch:", source)
                self.assertIn("test_*.py", source)
                with self.assertRaises(WorkflowFixtureError):
                    historical_workflow_path(ROOT, relative)

    def test_unknown_or_traversing_name_is_rejected(self):
        for relative in (
            "../elsewhere.yml",
            "/etc/passwd",
            ".github/workflows/unknown.yml",
            ".github/workflows/../hepta-memory-strong-rag.yml",
        ):
            with self.subTest(relative=relative):
                with self.assertRaises(WorkflowFixtureError):
                    historical_workflow_path(self.root, relative)

    def test_changed_original_bytes_are_rejected(self):
        target = self.root / CARRIER / STRICT_WORKFLOW
        target.write_bytes(target.read_bytes() + b"\n")
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(self.root, STRICT_WORKFLOW)

    def test_missing_original_does_not_fall_back_to_live_file(self):
        target = self.root / CARRIER / STRICT_WORKFLOW
        data = target.read_bytes()
        target.unlink()
        active = self.root / STRICT_WORKFLOW
        active.parent.mkdir(parents=True, exist_ok=True)
        active.write_bytes(data)
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(self.root, STRICT_WORKFLOW)

    def test_unexpected_active_copy_is_rejected_even_when_bytes_match(self):
        active = self.root / STRICT_WORKFLOW
        active.parent.mkdir(parents=True, exist_ok=True)
        active.write_bytes((self.root / CARRIER / STRICT_WORKFLOW).read_bytes())
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(self.root, STRICT_WORKFLOW)

    def test_archive_symlink_is_rejected(self):
        target = self.root / CARRIER / STRICT_WORKFLOW
        other = self.root / "real-workflow.yml"
        target.rename(other)
        target.symlink_to(other)
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(self.root, STRICT_WORKFLOW)

    def test_archive_parent_symlink_is_rejected(self):
        parent = (self.root / CARRIER / STRICT_WORKFLOW).parent
        other = self.root / "real-workflows"
        parent.rename(other)
        parent.symlink_to(other, target_is_directory=True)
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(self.root, STRICT_WORKFLOW)

    def test_archive_hardlink_is_rejected(self):
        target = self.root / CARRIER / STRICT_WORKFLOW
        os.link(target, self.root / "second-link.yml")
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(self.root, STRICT_WORKFLOW)

    def test_oversized_original_is_rejected_before_unbounded_read(self):
        target = self.root / CARRIER / STRICT_WORKFLOW
        target.write_bytes(b"x" * (MAX_INPUT_BYTES + 1))
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(self.root, STRICT_WORKFLOW)

    def test_snapshot_has_exact_yaml_and_real_checkout_source_bytes(self):
        with strict_source_snapshot(self.root) as directory:
            snapshot = Path(directory)
            self.assertEqual(
                sorted(
                    str(p.relative_to(snapshot))
                    for p in snapshot.rglob("*")
                    if p.is_file()
                ),
                sorted((STRICT_WORKFLOW, *STRICT_SOURCE_INPUTS)),
            )
            for relative in STRICT_SOURCE_INPUTS:
                self.assertEqual(
                    (snapshot / relative).read_bytes(),
                    (self.root / relative).read_bytes(),
                )
            self.assertEqual(
                (snapshot / STRICT_WORKFLOW).read_bytes(),
                (self.root / CARRIER / STRICT_WORKFLOW).read_bytes(),
            )
            self.assertFalse((self.root / STRICT_WORKFLOW).exists())

    def test_snapshot_rejects_missing_real_checkout_source(self):
        (self.root / STRICT_SOURCE_INPUTS[0]).unlink()
        with self.assertRaises(FileNotFoundError):
            strict_source_snapshot(self.root)

    def test_snapshot_rejects_source_symlink(self):
        source = self.root / STRICT_SOURCE_INPUTS[0]
        other = self.root / "source.py"
        source.rename(other)
        source.symlink_to(other)
        with self.assertRaises(WorkflowFixtureError):
            strict_source_snapshot(self.root)

    def test_strong_rag_checks_its_separate_format_fixture(self):
        related = (
            self.root
            / CARRIER
            / ".github/workflows/hepta-memory-review-format-final.yml"
        )
        related.write_text("name: replaced format gate\n")
        with self.assertRaises(WorkflowFixtureError):
            historical_workflow_path(
                self.root, ".github/workflows/hepta-memory-strong-rag.yml"
            )


if __name__ == "__main__":
    unittest.main()
