"""Recorded replay inputs retain complete bytes without exempting authored neighbors."""

import errno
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
    "repo_format_recorded_replay_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)
Q32 = Path(
    "research/ndu_portfolio_continuation_20261229/"
    "ordinary_leaf_q32_actual_v1/actual_originals/q32_bridge/source"
)
RUNTIME = Path("tools/hcsn/hia_feedback_field_20261230_r11/runtime_recovery")
FAILED = RUNTIME / "qualification_pocket4_a2ddeab4_failed"


class RecordedReplayFormatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="recorded replay format ")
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
        catalogs = (
            (Q32, Q32 / "SOURCE_FREEZE_V1.json", "members"),
            (
                RUNTIME / "formatted_source",
                RUNTIME / "FORMATTED_SOURCE_MANIFEST.json",
                "formatted",
            ),
            (RUNTIME, RUNTIME / "HEXFIX_REVISION.json", "hex"),
            (FAILED, FAILED / "PUBLICATION_MANIFEST.json", "public"),
            (
                Path("research/cell_system_review_20261231/mixed_kernel_r1"),
                Path(
                    "research/cell_system_review_20261231/"
                    "mixed_kernel_r1/FORMATTED_SOURCE_CANDIDATE.json"
                ),
                "mixed_review",
            ),
            (
                Path(
                    "research/cell_system_review_20261231/native_readiness_targeted_3p2_r1"
                ),
                Path(
                    "research/cell_system_review_20261231/native_readiness_targeted_3p2_r1/"
                    "TARGETED_3P2_R1_FIXTURE_SOURCE_MANIFEST.json"
                ),
                "targeted_fixture",
            ),
        )
        for directory, manifest, layout in catalogs:
            raw = (FMT.REPO_ROOT / manifest).read_bytes()
            document = json.loads(raw)
            if layout == "members":
                rows = {row["path"]: row for row in document["members"]}
                names = {name for name in rows if name.endswith(".rs")}
            elif layout == "formatted":
                rows = document["files"]
                names = set(rows)
            elif layout == "hex":
                rows = {
                    "hexfix_source/" + name: row["after"]
                    for name, row in document["changes"].items()
                }
                names = set(rows) | {"hex_format_check.rs"}
                rows.update(
                    ("formatted_source/" + name, row["before"])
                    for name, row in document["changes"].items()
                )
                rows["hex_format_check.rs"] = document["standard_library_format_check"]
            elif layout == "mixed_review":
                rows = {
                    Path(row["publication_path"]).relative_to(directory).as_posix(): row
                    for row in document["files"]
                }
                names = set(rows)
            elif layout == "targeted_fixture":
                rows = {
                    "shared_terminal_runtime_test_support.before.rs": document[
                        "before"
                    ],
                    "shared_terminal_runtime_test_support.candidate.rs": document[
                        "candidate"
                    ],
                    "READINESS_FIX_R0.patch": document["patch"],
                }
                names = {name for name in rows if name.endswith(".rs")}
            else:
                rows = document["public_member_hashes"]
                names = {"hex_format_check.rs"}
            payloads = {directory / name for name in rows}
            selected = {(directory / name).as_posix() for name in names}
            cls.records.append((directory, manifest, raw, payloads, selected))
            for relative in {manifest, *payloads}:
                target = cls.root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                original = (FMT.REPO_ROOT / relative).read_bytes()
                if target.exists():
                    assert target.read_bytes() == original
                else:
                    shutil.copyfile(FMT.REPO_ROOT / relative, target)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        target = patch.object(FMT, "REPO_ROOT", self.root)
        target.start()
        self.addCleanup(target.stop)

    def test_complete_records_preserve_selected_bytes_in_both_format_modes(self):
        selected = set().union(*(row[4] for row in self.records))
        before = {path: (self.root / path).read_bytes() for path in selected}
        self.assertEqual(
            FMT.retained_recorded_replay_reference_paths(selected), selected
        )
        self.assertEqual(FMT.scoped_formatter_groups(sorted(selected), check=True), ())
        self.assertEqual(FMT.scoped_formatter_groups(sorted(selected), check=False), ())
        self.assertEqual(
            before, {path: (self.root / path).read_bytes() for path in selected}
        )

    def test_authored_neighbors_retain_the_original_formatter(self):
        for directory, _manifest, _raw, _payloads, selected in self.records:
            with self.subTest(directory=directory):
                authored = directory / "new_authored.rs"
                target = self.root / authored
                target.write_text("pub fn new_authored( ){}\n")
                try:
                    groups = FMT.scoped_formatter_groups(
                        sorted(selected | {authored.as_posix()}), check=True
                    )
                    self.assertEqual([group.name for group in groups], ["Rust"])
                    self.assertEqual(
                        [
                            command.args[-1]
                            for group in groups
                            for command in group.commands
                        ],
                        [str(target)],
                    )
                finally:
                    target.unlink()

    def test_selected_last_byte_drift_is_rejected(self):
        for directory, _manifest, _raw, _payloads, selected in self.records:
            target = self.root / sorted(selected)[0]
            original = target.read_bytes()
            with self.subTest(directory=directory):
                try:
                    target.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                    with self.assertRaisesRegex(ValueError, "recorded replay drift"):
                        FMT.retained_recorded_replay_reference_paths(selected)
                finally:
                    target.write_bytes(original)

    def test_every_unselected_payload_is_checked(self):
        for directory, _manifest, _raw, payloads, selected in self.records:
            single = {sorted(selected)[0]}
            for relative in sorted(payloads):
                if relative.as_posix() in single:
                    continue
                target = self.root / relative
                original = target.read_bytes()
                with self.subTest(directory=directory, payload=relative):
                    try:
                        target.write_bytes(original + b"\n")
                        with self.assertRaises(ValueError):
                            FMT.retained_recorded_replay_reference_paths(single)
                    finally:
                        target.write_bytes(original)

    def test_manifest_rebinding_cannot_authorize_changes(self):
        for directory, manifest, raw, _payloads, selected in self.records:
            target = self.root / manifest
            with self.subTest(directory=directory):
                try:
                    document = json.loads(raw)
                    document["schema"] += ".rebound"
                    target.write_text(json.dumps(document))
                    with self.assertRaises(ValueError):
                        FMT.retained_recorded_replay_reference_paths(selected)
                finally:
                    target.write_bytes(raw)

    def test_missing_payload_is_rejected(self):
        for directory, _manifest, _raw, _payloads, selected in self.records:
            target = self.root / sorted(selected)[0]
            saved = target.with_name("saved-original")
            target.rename(saved)
            with self.subTest(directory=directory):
                try:
                    with self.assertRaisesRegex(
                        ValueError, "cannot read recorded replay"
                    ):
                        FMT.retained_recorded_replay_reference_paths(selected)
                finally:
                    saved.rename(target)

    def test_symlink_payload_is_rejected(self):
        for directory, _manifest, _raw, _payloads, selected in self.records:
            target = self.root / sorted(selected)[0]
            saved = target.with_name("saved-original")
            target.rename(saved)
            with self.subTest(directory=directory):
                try:
                    target.symlink_to(saved)
                    with self.assertRaisesRegex(ValueError, "symlink/path"):
                        FMT.retained_recorded_replay_reference_paths(selected)
                finally:
                    if target.is_symlink():
                        target.unlink()
                    saved.rename(target)

    def test_hardlink_payload_is_rejected(self):
        for directory, _manifest, _raw, _payloads, selected in self.records:
            target = self.root / sorted(selected)[0]
            alias = target.with_name("extra-hardlink")
            with self.subTest(directory=directory):
                try:
                    os.link(target, alias)
                    with self.assertRaisesRegex(ValueError, "file kind"):
                        FMT.retained_recorded_replay_reference_paths(selected)
                finally:
                    alias.unlink()

    def test_directory_payload_is_rejected_before_reading(self):
        for directory, _manifest, _raw, _payloads, selected in self.records:
            target = self.root / sorted(selected)[0]
            saved = target.with_name("saved-original")
            target.rename(saved)
            with self.subTest(directory=directory):
                try:
                    target.mkdir()
                    with self.assertRaisesRegex(ValueError, "file kind"):
                        FMT.retained_recorded_replay_reference_paths(selected)
                finally:
                    target.rmdir()
                    saved.rename(target)

    def test_manifest_symlink_is_rejected(self):
        directory, manifest, _raw, _payloads, selected = self.records[0]
        target = self.root / manifest
        saved = target.with_name("saved-manifest")
        target.rename(saved)
        try:
            target.symlink_to(saved)
            with self.assertRaisesRegex(ValueError, "symlink/path"):
                FMT.retained_recorded_replay_reference_paths(selected)
        finally:
            target.unlink()
            saved.rename(target)

    def test_same_bytes_new_inode_is_rejected_and_the_actual_handle_is_closed(self):
        selected = self.records[0][4]
        target = self.root / sorted(selected)[0]
        saved = target.with_name("saved-original")
        original = target.read_bytes()
        original_open = os.open
        opened = []
        replaced = []

        def replace_before_open(path, flags, *args, **kwargs):
            if Path(path) == target and not replaced:
                target.rename(saved)
                target.write_bytes(original)
                replaced.append(True)
                fd = original_open(path, flags, *args, **kwargs)
                opened.append(fd)
                return fd
            return original_open(path, flags, *args, **kwargs)

        try:
            with patch.object(FMT.os, "open", side_effect=replace_before_open):
                with self.assertRaisesRegex(ValueError, "changed before reading"):
                    FMT.retained_recorded_replay_reference_paths(selected)
            self.assertEqual(len(opened), 1)
            with self.assertRaises(OSError) as result:
                os.fstat(opened[0])
            self.assertEqual(result.exception.errno, errno.EBADF)
        finally:
            if replaced:
                target.unlink()
                saved.rename(target)

    def test_configuration_expansion_keeps_new_source_in_scope(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        config = self.root / "rustfmt.toml"
        authored = self.root / "authored.rs"
        config.write_text("max_width=100\n")
        authored.write_text("pub fn authored() {}\n")
        try:
            subprocess.run(["git", "add", "."], cwd=self.root, check=True)
            self.assertEqual(
                FMT.rust_configuration_scope(["rustfmt.toml"]), ["authored.rs"]
            )
        finally:
            config.unlink()
            authored.unlink()

    def test_unrelated_source_does_not_require_archived_metadata(self):
        with tempfile.TemporaryDirectory() as empty:
            with patch.object(FMT, "REPO_ROOT", Path(empty)):
                self.assertEqual(
                    FMT.retained_recorded_replay_reference_paths(
                        {"codex-rs/new/src/lib.rs"}
                    ),
                    set(),
                )


if __name__ == "__main__":
    unittest.main()
