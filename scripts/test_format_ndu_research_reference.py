"""Historical NDU freezes remain exact without excluding newly authored source."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "repo_format_ndu_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)
ROOT = Path("research/ndu_portfolio_continuation_20261229")
DIRECTORIES = (
    ROOT / "controlled_drift_ledger_v1",
    ROOT / "restart_family_source_v1",
)
OWNER = DIRECTORIES[0] / "source/research_drift_ledger.rs"


class NduResearchReferenceFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="ndu original format ")
        cls.root = Path(cls.temporary.name).resolve()
        # Admit the complete immutable inputs before switching the fixture root.
        # The original per-record drift and new-neighbor checks remain active.
        for relative in (
            FMT.verified_verbatim_fixture_paths() | FMT.verified_frozen_snapshot_paths()
        ):
            target = cls.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((FMT.REPO_ROOT / relative).read_bytes())
        cls.rows = {}
        cls.original_manifests = {}
        for directory in DIRECTORIES:
            manifest = directory / "SOURCE_FREEZE_V1.json"
            raw = (FMT.REPO_ROOT / manifest).read_bytes()
            cls.original_manifests[manifest] = raw
            rows = json.loads(raw)["files"]
            cls.rows[directory] = rows
            for relative in ["SOURCE_FREEZE_V1.json", *(row["path"] for row in rows)]:
                target = cls.root / directory / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(FMT.REPO_ROOT / directory / relative, target)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        patcher = patch.object(FMT, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_only_fourteen_pinned_inputs_are_retained(self):
        sources = {
            (directory / row["path"]).as_posix()
            for directory, rows in self.rows.items()
            for row in rows
            if row["path"].endswith(".rs")
        }
        retained = FMT.retained_ndu_research_reference_paths(sources)
        self.assertEqual(len(retained), 14)
        self.assertTrue(retained <= sources)
        self.assertIn(OWNER.as_posix(), retained)
        for manifest, raw in self.original_manifests.items():
            self.assertEqual((self.root / manifest).read_bytes(), raw)

    def test_new_neighbor_stays_in_original_rust_formatter_scope(self):
        authored = OWNER.with_name("new_authored.rs")
        target = self.root / authored
        target.write_text("pub fn authored( ){}\n")
        self.addCleanup(target.unlink)
        before = (self.root / OWNER).read_bytes()
        groups = FMT.scoped_formatter_groups(
            [OWNER.as_posix(), authored.as_posix()], check=True
        )
        self.assertEqual([group.name for group in groups], ["Rust"])
        self.assertEqual(
            [command.args[-1] for group in groups for command in group.commands],
            [str(target)],
        )
        self.assertEqual((self.root / OWNER).read_bytes(), before)

    def test_unselected_dependency_drift_blocks_retention(self):
        path = self.root / DIRECTORIES[0] / "basis/runtime/research_count_confidence.rs"
        before = path.read_bytes()
        try:
            path.write_bytes(before + b"\n")
            with self.assertRaisesRegex(ValueError, "research drift"):
                FMT.retained_ndu_research_reference_paths({OWNER.as_posix()})
        finally:
            path.write_bytes(before)

    def test_rebinding_manifest_does_not_accept_changed_source(self):
        manifest = self.root / DIRECTORIES[0] / "SOURCE_FREEZE_V1.json"
        raw = manifest.read_bytes()
        path = self.root / OWNER
        original = path.read_bytes()
        try:
            document = json.loads(raw)
            for row in document["files"]:
                if row["path"] == "source/research_drift_ledger.rs":
                    row["bytes"] += 1
            manifest.write_text(json.dumps(document))
            path.write_bytes(original + b"\n")
            with self.assertRaisesRegex(ValueError, "manifest changed"):
                FMT.retained_ndu_research_reference_paths({OWNER.as_posix()})
        finally:
            path.write_bytes(original)
            manifest.write_bytes(raw)

    def test_missing_symlink_and_hardlink_payloads_fail_closed(self):
        path = self.root / OWNER
        saved = path.with_name("saved-original")
        path.rename(saved)
        try:
            with self.assertRaisesRegex(ValueError, "cannot read"):
                FMT.retained_ndu_research_reference_paths({OWNER.as_posix()})
            path.symlink_to(saved)
            with self.assertRaisesRegex(ValueError, "symlink/path"):
                FMT.retained_ndu_research_reference_paths({OWNER.as_posix()})
            path.unlink()
            os.link(saved, path)
            with self.assertRaisesRegex(ValueError, "file kind"):
                FMT.retained_ndu_research_reference_paths({OWNER.as_posix()})
        finally:
            if path.exists() or path.is_symlink():
                path.unlink()
            saved.rename(path)

    def test_unrelated_inputs_do_not_require_frozen_catalogs(self):
        with tempfile.TemporaryDirectory() as empty:
            with patch.object(FMT, "REPO_ROOT", Path(empty)):
                self.assertEqual(
                    FMT.retained_ndu_research_reference_paths(
                        {"codex-rs/new/src/lib.rs"}
                    ),
                    set(),
                )


if __name__ == "__main__":
    unittest.main()
