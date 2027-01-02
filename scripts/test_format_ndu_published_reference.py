"""Keep fixed research publications exact and ordinary neighbors in scope."""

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
    "repo_format_published_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)
ROOT = Path("research/ndu_portfolio_continuation_20261229")
CATALOGS = (
    (ROOT / "calibrated_history_d2_source_v1", "SOURCE_FREEZE_V1.json"),
    (ROOT / "weighted_occupancy_kernel_source_v1", "FREEZE_V1.json"),
    (ROOT / "hia_process_record_observe_source_v1", "ROOT_PUBLICATION_HANDOFF_V1.json"),
    (ROOT / "terminal_kernel_coherence_source_v1", "PUBLICATION_HANDOFF_V1.json"),
    (ROOT / "time_uniform_confidence_actual_v1", "PUBLICATION_INDEX_V1.json"),
)


class PublishedReferenceFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="published frozen format ")
        cls.root = Path(cls.temporary.name).resolve()
        # Admit the complete immutable inputs before switching the fixture root.
        # The original per-record drift and new-neighbor checks remain active.
        for relative in (
            FMT.verified_verbatim_fixture_paths() | FMT.verified_frozen_snapshot_paths()
        ):
            target = cls.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((FMT.REPO_ROOT / relative).read_bytes())
        cls.records = []
        for directory, name in CATALOGS:
            raw = (FMT.REPO_ROOT / directory / name).read_bytes()
            document = json.loads(raw)
            selected = {
                (directory / row["path"]).as_posix()
                for row in document["files"]
                if row["path"].endswith(".rs")
                or Path(row["path"]).name == "BUILD.bazel"
            }
            cls.records.append((directory, name, raw, document, selected))
            for relative in [name, *(row["path"] for row in document["files"])]:
                target = cls.root / directory / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(FMT.REPO_ROOT / directory / relative, target)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        target = patch.object(FMT, "REPO_ROOT", self.root)
        target.start()
        self.addCleanup(target.stop)

    def test_exact_archives_are_admitted_without_running_formatters_on_them(self):
        selected = set().union(*(row[4] for row in self.records))
        before = {path: (self.root / path).read_bytes() for path in selected}
        self.assertEqual(FMT.retained_ndu_research_reference_paths(selected), selected)
        self.assertEqual(FMT.scoped_formatter_groups(sorted(selected), check=True), ())
        self.assertEqual(FMT.scoped_formatter_groups(sorted(selected), check=False), ())
        self.assertEqual(
            before, {path: (self.root / path).read_bytes() for path in selected}
        )

    def test_full_buildifier_scope_preserves_only_registered_build_inputs(self):
        builds = sorted(
            path
            for row in self.records
            for path in row[4]
            if path.endswith("BUILD.bazel")
        )
        ordinary = "codex-rs/example/BUILD.bazel"
        group = FMT.buildifier_formatter_group(check=True, paths=[*builds, ordinary])
        self.assertEqual(group.commands[0].args[-1], ordinary)
        self.assertTrue(all(path not in group.commands[0].args for path in builds))

    def test_new_rust_and_bazel_neighbors_keep_original_formatters(self):
        for directory, _name, _raw, _document, selected in self.records:
            with self.subTest(directory=directory):
                rust = directory / "new_authored.rs"
                bazel = directory / "BUILD.new.bazel"
                (self.root / rust).write_text("pub fn authored( ){}\n")
                (self.root / bazel).write_text('filegroup(name="authored")\n')
                try:
                    paths = [*selected, rust.as_posix(), bazel.as_posix()]
                    groups = FMT.scoped_formatter_groups(sorted(paths), check=True)
                    self.assertEqual(
                        {group.name for group in groups}, {"Rust", "Bazel/Starlark"}
                    )
                    args = [
                        arg
                        for group in groups
                        for command in group.commands
                        for arg in command.args
                    ]
                    self.assertIn(str(self.root / rust), args)
                    self.assertIn(bazel.as_posix(), args)
                finally:
                    (self.root / rust).unlink()
                    (self.root / bazel).unlink()

    def test_selected_last_byte_drift_is_rejected(self):
        for directory, _name, _raw, _document, selected in self.records:
            path = self.root / sorted(selected)[0]
            original = path.read_bytes()
            with self.subTest(directory=directory):
                try:
                    path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                    with self.assertRaisesRegex(ValueError, "research drift"):
                        FMT.retained_ndu_research_reference_paths(selected)
                finally:
                    path.write_bytes(original)

    def test_unselected_review_payload_is_still_required(self):
        for directory, _name, _raw, document, selected in self.records:
            row = next(
                row for row in document["files"] if row["path"].endswith(".json")
            )
            path = self.root / directory / row["path"]
            original = path.read_bytes()
            with self.subTest(directory=directory):
                try:
                    path.write_bytes(original + b"\n")
                    with self.assertRaisesRegex(ValueError, "research drift"):
                        FMT.retained_ndu_research_reference_paths({sorted(selected)[0]})
                finally:
                    path.write_bytes(original)

    def test_manifest_rebinding_cannot_authorize_drift(self):
        for directory, name, raw, document, selected in self.records:
            manifest = self.root / directory / name
            path = self.root / directory / document["files"][0]["path"]
            original = path.read_bytes()
            rebound = json.loads(raw)
            rebound["files"][0]["bytes"] += 1
            with self.subTest(directory=directory):
                try:
                    path.write_bytes(original + b"\n")
                    manifest.write_text(json.dumps(rebound))
                    with self.assertRaisesRegex(ValueError, "manifest changed"):
                        FMT.retained_ndu_research_reference_paths(selected)
                finally:
                    path.write_bytes(original)
                    manifest.write_bytes(raw)

    def test_missing_payload_is_rejected(self):
        for directory, _name, _raw, _document, selected in self.records:
            path = self.root / sorted(selected)[0]
            saved = path.with_name("saved-original")
            path.rename(saved)
            with self.subTest(directory=directory):
                try:
                    with self.assertRaisesRegex(ValueError, "cannot read"):
                        FMT.retained_ndu_research_reference_paths(selected)
                finally:
                    saved.rename(path)

    def test_symlink_payload_is_rejected(self):
        for directory, _name, _raw, _document, selected in self.records:
            path = self.root / sorted(selected)[0]
            saved = path.with_name("saved-original")
            path.rename(saved)
            with self.subTest(directory=directory):
                try:
                    path.symlink_to(saved)
                    with self.assertRaisesRegex(ValueError, "symlink/path"):
                        FMT.retained_ndu_research_reference_paths(selected)
                finally:
                    if path.is_symlink():
                        path.unlink()
                    saved.rename(path)

    def test_hardlink_payload_is_rejected(self):
        for directory, _name, _raw, _document, selected in self.records:
            path = self.root / sorted(selected)[0]
            alias = path.with_name("extra-hardlink")
            with self.subTest(directory=directory):
                try:
                    os.link(path, alias)
                    with self.assertRaisesRegex(ValueError, "file kind"):
                        FMT.retained_ndu_research_reference_paths(selected)
                finally:
                    if alias.exists():
                        alias.unlink()

    def test_directory_payload_is_rejected_before_reading(self):
        for directory, _name, _raw, _document, selected in self.records:
            path = self.root / sorted(selected)[0]
            saved = path.with_name("saved-original")
            path.rename(saved)
            with self.subTest(directory=directory):
                try:
                    path.mkdir()
                    with self.assertRaisesRegex(ValueError, "file kind"):
                        FMT.retained_ndu_research_reference_paths(selected)
                finally:
                    if path.is_dir():
                        path.rmdir()
                    saved.rename(path)

    def test_unrelated_inputs_do_not_require_archive_metadata(self):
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
