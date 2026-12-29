"""Exercise the unchanged document gate and exact frozen-evidence relocation."""

import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import hepta_editing_evidence as evidence


SPEC = importlib.util.spec_from_file_location(
    "hepta_docs_evidence_paths", Path(__file__).with_name("hepta-docs.py")
)
DOCS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DOCS)
SYSTEM = DOCS.load("docs/governance/DOCUMENT_SYSTEM.json")


class EvidencePathTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.raw = (evidence.ROOT / evidence.NEW_STATUS).read_bytes()
        self.current = self.root / evidence.NEW_STATUS
        self.current.parent.mkdir(parents=True)
        self.current.write_bytes(self.raw)

    def test_old_name_is_rejected_and_new_name_passes_the_real_gate(self):
        with patch.object(DOCS, "ROOT", self.root):
            with self.assertRaisesRegex(SystemExit, "legacy paths"):
                DOCS.verify_legacy(SYSTEM, [evidence.OLD_STATUS])
            DOCS.verify_legacy(SYSTEM, [evidence.NEW_STATUS])

    def test_inventory_uses_the_same_unchanged_contract(self):
        for path, expected in ((evidence.OLD_STATUS, 1), (evidence.NEW_STATUS, 0)):
            with (
                self.subTest(path=path),
                patch.object(DOCS, "tracked", return_value=[path]),
            ):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(DOCS.inventory(), expected)
                inventory = json.loads(output.getvalue())
                self.assertEqual(inventory["count"], expected)
                if expected:
                    self.assertEqual(
                        inventory["matches"],
                        [{"path": path, "rule": "versioned-development-plan"}],
                    )

    def test_other_legacy_document_names_remain_rejected(self):
        for path in (
            "research/another/QUALIFICATION_STATUS_v2.json",
            "docs/DEVELOPMENT_PLAN_V7.md",
            "tools/archive/MASTER_PLAN.yaml",
        ):
            with (
                self.subTest(path=path),
                self.assertRaisesRegex(SystemExit, "legacy paths"),
            ):
                DOCS.verify_legacy(SYSTEM, [path])

    def test_frozen_manifest_entry_still_verifies_the_original_bytes(self):
        manifest_path = evidence.ROOT / evidence.EDITING / "PUBLICATION_MANIFEST.json"
        manifest = json.loads(manifest_path.read_bytes())
        entry = next(
            item for item in manifest["files"] if item["path"] == evidence.OLD_STATUS
        )
        path = evidence.evidence_view(self.root) / entry["path"]
        self.assertEqual(path, self.current)
        self.assertEqual(path.read_bytes(), self.raw)
        self.assertEqual(path.stat().st_size, entry["bytes"])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry["sha256"])

    def test_joined_directory_path_resolves_for_the_original_editing_verifier(self):
        view = evidence.evidence_view(self.root)
        base = view / evidence.EDITING / "results" / "pocket4_v1"
        self.assertEqual((base / "QUALIFICATION_STATUS.json").read_bytes(), self.raw)

    def test_relocation_does_not_apply_to_any_other_path(self):
        view = evidence.evidence_view(self.root)
        unrelated = "research/another/QUALIFICATION_STATUS.json"
        self.assertEqual(view / unrelated, self.root / unrelated)
        with self.assertRaises(FileNotFoundError):
            (view / unrelated).read_bytes()

    def test_missing_status_is_not_accepted(self):
        self.current.unlink()
        with self.assertRaises(FileNotFoundError):
            evidence.evidence_view(self.root)

    def test_changed_bytes_are_rejected_even_with_the_same_size(self):
        self.current.write_bytes(self.raw.replace(b"succeeded", b"succeedeD"))
        with self.assertRaisesRegex(ValueError, "saved status identity changed"):
            evidence.evidence_view(self.root)

    def test_changed_size_is_rejected(self):
        self.current.write_bytes(self.raw + b"\n")
        with self.assertRaisesRegex(ValueError, "saved status identity changed"):
            evidence.evidence_view(self.root)

    def test_original_path_cannot_coexist_with_the_relocated_status(self):
        (self.root / evidence.OLD_STATUS).write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError, "legacy status path still exists"):
            evidence.evidence_view(self.root)

    def test_a_later_read_rechecks_the_status_identity(self):
        path = evidence.evidence_view(self.root) / evidence.OLD_STATUS
        self.current.write_bytes(self.raw.replace(b"succeeded", b"succeedeD"))
        with self.assertRaisesRegex(ValueError, "saved status identity changed"):
            path.read_bytes()

    def test_changed_frozen_verifier_is_rejected_before_execution(self):
        source, _ = evidence.VERIFIERS["editing"]
        path = self.root / source
        path.parent.mkdir(parents=True)
        path.write_text("raise AssertionError('must not execute')\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "frozen verifier identity changed"):
            evidence.verify("editing", self.root)


if __name__ == "__main__":
    unittest.main()
