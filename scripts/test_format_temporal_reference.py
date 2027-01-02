"""Frozen whole-crate references stay byte-pinned while new code is formatted."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "repo_format_temporal_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)
DIRECTORY = Path("hia/tests/fixtures/neuron_temporal_trace")
ORIGINALS = DIRECTORY / "originals"
OWNER = ORIGINALS / "codex-rs/hepta-neuron/src/temporal_trace.rs"
LOCK = ORIGINALS / "codex-rs/Cargo.lock"


class TemporalReferenceFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="temporal original format ")
        cls.root = Path(cls.temporary.name).resolve()
        # Admit the complete immutable inputs before switching the fixture root.
        # The original per-record drift and new-neighbor checks remain active.
        for relative in (
            FMT.verified_verbatim_fixture_paths() | FMT.verified_frozen_snapshot_paths()
        ):
            target = cls.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((FMT.REPO_ROOT / relative).read_bytes())
        shutil.copytree(FMT.REPO_ROOT / DIRECTORY, cls.root / DIRECTORY)
        cls.manifest = cls.root / DIRECTORY / "manifest.json"
        cls.original_manifest = cls.manifest.read_bytes()
        cls.rows = json.loads(cls.original_manifest)["files"]

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        patcher = patch.object(FMT, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_complete_catalog_is_admitted_and_only_catalog_members_are_retained(self):
        selected = {row["fixture_path"] for row in self.rows.values()}
        authored = (ORIGINALS / "new_authored.rs").as_posix()
        self.assertEqual(
            FMT.retained_temporal_reference_paths(selected | {authored}), selected
        )
        self.assertEqual(len(selected), 303)
        self.assertEqual(self.manifest.read_bytes(), self.original_manifest)

    def test_scoped_format_keeps_authored_neighbor_and_preserves_original(self):
        authored = ORIGINALS / "codex-rs/hepta-neuron/src/new_authored.rs"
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

    def test_unselected_original_drift_blocks_retention(self):
        path = self.root / LOCK
        before = path.read_bytes()
        try:
            path.write_bytes(before + b"\n")
            with self.assertRaisesRegex(ValueError, "reference drift"):
                FMT.retained_temporal_reference_paths({OWNER.as_posix()})
        finally:
            path.write_bytes(before)

    def test_rebinding_manifest_cannot_accept_modified_original(self):
        path = self.root / LOCK
        before = path.read_bytes()
        try:
            document = json.loads(self.original_manifest)
            document["files"]["codex-rs/Cargo.lock"]["bytes"] += 1
            self.manifest.write_text(json.dumps(document))
            path.write_bytes(before + b"\n")
            with self.assertRaisesRegex(ValueError, "manifest changed"):
                FMT.retained_temporal_reference_paths({OWNER.as_posix()})
        finally:
            path.write_bytes(before)
            self.manifest.write_bytes(self.original_manifest)

    def test_missing_symlink_hardlink_and_mode_drift_fail_closed(self):
        path = self.root / LOCK
        saved = path.with_name("retained-lock-copy")
        before = path.read_bytes()
        mode = path.stat().st_mode & 0o777
        path.rename(saved)
        try:
            with self.assertRaisesRegex(ValueError, "cannot read"):
                FMT.retained_temporal_reference_paths({OWNER.as_posix()})
            path.symlink_to(saved)
            with self.assertRaisesRegex(ValueError, "symlink"):
                FMT.retained_temporal_reference_paths({OWNER.as_posix()})
            path.unlink()
            os.link(saved, path)
            with self.assertRaisesRegex(ValueError, "mode"):
                FMT.retained_temporal_reference_paths({OWNER.as_posix()})
            path.unlink()
            path.write_bytes(before)
            path.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "mode"):
                FMT.retained_temporal_reference_paths({OWNER.as_posix()})
        finally:
            if path.exists() or path.is_symlink():
                path.unlink()
            saved.rename(path)
            path.chmod(mode)

    def test_configuration_expansion_preserves_catalog_and_keeps_new_source(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        config = self.root / "rustfmt.toml"
        authored = self.root / "authored.rs"
        config.write_text("max_width=100\n")
        authored.write_text("pub fn authored() {}\n")
        self.addCleanup(config.unlink)
        self.addCleanup(authored.unlink)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        self.assertEqual(
            FMT.rust_configuration_scope(["rustfmt.toml"]), ["authored.rs"]
        )

    def test_full_build_inventory_preserves_originals_and_keeps_new_build_file(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        authored = self.root / "BUILD.bazel"
        authored.write_text('filegroup(name="authored")\n')
        self.addCleanup(authored.unlink)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        originals = {
            row["fixture_path"]
            for row in self.rows.values()
            if FMT.is_bazel_source(Path(row["fixture_path"]))
        }
        self.assertTrue(originals)
        group = FMT.buildifier_formatter_group(check=True)
        arguments = {arg for command in group.commands for arg in command.args}
        self.assertFalse(arguments & originals)
        self.assertIn("BUILD.bazel", arguments)

    def test_unrelated_sources_do_not_require_temporal_fixture(self):
        with tempfile.TemporaryDirectory() as empty:
            with patch.object(FMT, "REPO_ROOT", Path(empty)):
                self.assertEqual(
                    FMT.retained_temporal_reference_paths({"codex-rs/new/src/lib.rs"}),
                    set(),
                )


if __name__ == "__main__":
    unittest.main()
