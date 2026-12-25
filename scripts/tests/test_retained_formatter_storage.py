"""Exercise current formatter custody and read-only historical Rust routes."""

import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import test_hepta_format_scope as scope_fixture

FMT = scope_fixture.FMT
RETAINED = runpy.run_path(str(ROOT / "scripts/hepta_retained_rust.py"))
HISTORICAL = sorted(RETAINED["HISTORICAL_FIXTURE_PATHS"])
RR = [
    "research/rrsnn_v4/hepta/native_owner/src/config.rs",
    "research/rrsnn_v4/hepta/native_owner/src/main.rs",
    "research/rrsnn_v4/hepta/native_owner/src/model.rs",
    "research/rrsnn_v4/hepta/native_owner/src/repair.rs",
    "research/rrsnn_v4/hepta/rr_bridge_native/src/main.rs",
]
RR_MANIFEST = "research/rrsnn_v4/hepta/Cargo.toml"


class RetainedFormatterStorageTests(unittest.TestCase):
    git = scope_fixture.FormatterScopeTests.git
    write = scope_fixture.FormatterScopeTests.write

    def setUp(self):
        # Reuse the existing real Git fixture, without inheriting its tests.
        scope_fixture.FormatterScopeTests.setUp(self)
        for relative in (
            RETAINED["HISTORICAL_FIXTURE_MANIFEST"],
            *HISTORICAL,
            RR_MANIFEST,
            *RR,
        ):
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / relative).read_bytes())
        self.index_path = self.root / RETAINED["COMPANION_STORAGE_INDEX"]
        self.rows = json.loads(self.index_path.read_bytes())["files"]

    def contents(self):
        return {
            path.relative_to(self.root).as_posix(): (
                path.stat().st_mode & 0o777,
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
            for path in self.root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(self.root).parts
        }

    def assert_planning_rejects(self):
        for check in (False, True):
            with self.subTest(check=check, scope="full"):
                with self.assertRaises((ValueError, OSError, KeyError)):
                    FMT.formatter_groups(check=check)
            with self.subTest(check=check, scope="scoped"):
                with self.assertRaises((ValueError, OSError, KeyError)):
                    FMT.scoped_formatter_groups(["scripts/unrelated.py"], check=check)

    def test_six_registered_containers_recover_exact_original_bytes(self):
        self.assertEqual(len(self.rows), 6)
        storage = runpy.run_path(str(self.root / RETAINED["RAW_EVIDENCE_RESTORER"]))
        registered = {row["original_path"]: row for row in self.rows}
        self.assertEqual(set(registered), set(RETAINED["INVENTORY"]["companions"]))
        for row in self.rows:
            with self.subTest(path=row["original_path"]):
                self.assertFalse((self.root / row["original_path"]).exists())
                original = storage["read_verified"](
                    self.root,
                    row["original_path"],
                    row["original_bytes"],
                    row["original_sha256"],
                    index=registered,
                )
                header = f"blob {len(original)}\0".encode()
                self.assertEqual(
                    hashlib.sha1(header + original).hexdigest(),
                    row["original_git_blob"],
                )

    def test_full_and_scoped_planning_read_every_companion_without_restoring_it(self):
        before = self.contents()
        for check in (False, True):
            self.assertTrue(FMT.formatter_groups(check=check))
            groups = FMT.scoped_formatter_groups(["scripts/unrelated.py"], check=check)
            self.assertEqual([group.name for group in groups], ["Python scripts"])
        self.assertEqual(self.contents(), before)
        for row in self.rows:
            self.assertFalse((self.root / row["original_path"]).exists())

    def test_each_container_mutation_is_rejected_before_any_formatter(self):
        for row in self.rows:
            with self.subTest(path=row["stored_path"]):
                path = self.root / row["stored_path"]
                original = path.read_bytes()
                changed = bytearray(original)
                changed[-1] ^= 1
                path.write_bytes(changed)
                try:
                    self.assert_planning_rejects()
                finally:
                    path.write_bytes(original)

    def test_each_missing_container_is_rejected_before_any_formatter(self):
        for row in self.rows:
            with self.subTest(path=row["stored_path"]):
                path = self.root / row["stored_path"]
                original = path.read_bytes()
                path.unlink()
                try:
                    self.assert_planning_rejects()
                finally:
                    path.write_bytes(original)

    def test_expanded_exact_original_does_not_bypass_changed_container(self):
        row = self.rows[0]
        storage = runpy.run_path(str(self.root / RETAINED["RAW_EVIDENCE_RESTORER"]))
        original = storage["read_verified"](
            self.root,
            row["original_path"],
            row["original_bytes"],
            row["original_sha256"],
            index={row["original_path"]: row},
        )
        expanded = self.root / row["original_path"]
        expanded.write_bytes(original)
        container = self.root / row["stored_path"]
        container.write_bytes(container.read_bytes() + b"\0")
        self.assert_planning_rejects()

    def test_same_bytes_container_symlink_is_rejected(self):
        path = self.root / self.rows[0]["stored_path"]
        exact = path.with_name(path.name + ".original")
        path.rename(exact)
        path.symlink_to(exact.name)
        self.assert_planning_rejects()

    def test_same_bytes_container_hardlink_is_rejected(self):
        path = self.root / self.rows[0]["stored_path"]
        exact = path.with_name(path.name + ".original")
        path.rename(exact)
        os.link(exact, path)
        self.assert_planning_rejects()

    def test_storage_index_drift_or_absence_is_rejected(self):
        original = self.index_path.read_bytes()
        self.index_path.write_bytes(original + b" ")
        self.assert_planning_rejects()
        self.index_path.unlink()
        self.assert_planning_rejects()

    def test_preformat_bytes_and_recorded_successor_cannot_be_rebound(self):
        source = self.root / RETAINED["PREFORMAT"]
        original = source.read_bytes()
        changed = bytearray(original)
        changed[-2] ^= 1
        with self.assertRaises(ValueError):
            RETAINED["verify_companion_storage"](self.root, bytes(changed))
        source.write_bytes(changed)
        self.assert_planning_rejects()

    def test_two_historical_fixtures_execute_only_read_only_2024_verification(self):
        before = self.contents()
        for check in (False, True):
            groups = FMT.scoped_formatter_groups(HISTORICAL, check=check)
            self.assertEqual(len(groups), 1)
            commands = groups[0].commands
            self.assertEqual(len(commands), 2)
            for relative, command in zip(HISTORICAL, commands):
                with self.subTest(path=relative, check=check):
                    self.assertEqual(command.args[0], sys.executable)
                    self.assertIn("--historical-fixture", command.args)
                    self.assertNotIn("rustfmt", command.args)
                    result = subprocess.run(
                        command.args,
                        cwd=command.cwd,
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(
                        result.stdout,
                        f"{relative}: historical Rust edition 2024 original bytes verified\n",
                    )
        self.assertEqual(self.contents(), before)

    def test_historical_source_byte_or_mode_drift_is_rejected(self):
        for relative in HISTORICAL:
            with self.subTest(path=relative):
                path = self.root / relative
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with self.assertRaises(ValueError):
                    FMT.rust_file_command(relative, check=False)
                path.write_bytes(original)
                path.chmod(0o755)
                try:
                    with self.assertRaises(ValueError):
                        FMT.rust_file_command(relative, check=True)
                finally:
                    path.chmod(0o644)

    def test_historical_manifest_drift_and_source_alias_are_rejected(self):
        manifest = self.root / RETAINED["HISTORICAL_FIXTURE_MANIFEST"]
        original = manifest.read_bytes()
        manifest.write_bytes(original + b" ")
        with self.assertRaises(ValueError):
            FMT.rust_file_command(HISTORICAL[0], check=True)
        manifest.write_bytes(original)
        source = self.root / HISTORICAL[0]
        exact = source.with_name(source.name + ".original")
        source.rename(exact)
        source.symlink_to(exact.name)
        with self.assertRaises((ValueError, OSError)):
            FMT.rust_file_command(HISTORICAL[0], check=True)

    def test_five_rr_sources_keep_their_current_cargo_2024_commands(self):
        for relative in RR:
            with self.subTest(path=relative):
                command = FMT.rust_file_command(relative, check=True)
                self.assertEqual(command.args[0:3], ("rustfmt", "--edition", "2024"))
                self.assertIn("--check", command.args)
                self.assertEqual(command.args[-1], str(self.root / relative))
                self.assertEqual(command.cwd, (self.root / RR_MANIFEST).parent)

    def test_unregistered_neighbor_keeps_normal_rustfmt_and_historical_profile_is_fixed(
        self,
    ):
        relative = "qualification/hcsn_training/current_neighbor.rs"
        (self.root / relative).write_text("fn main() {}\n")
        config = self.root / "qualification/hcsn_training/rustfmt.toml"
        config.write_text('edition = "2021"\n')
        command = FMT.rust_file_command(relative, check=True)
        self.assertEqual(command.args[0:3], ("rustfmt", "--edition", "2021"))
        for historical in HISTORICAL:
            readonly = FMT.rust_file_command(historical, check=False)
            self.assertIn("--historical-fixture", readonly.args)
            self.assertEqual(
                RETAINED["verify_historical_fixture"](self.root, historical), "2024"
            )


if __name__ == "__main__":
    unittest.main()
