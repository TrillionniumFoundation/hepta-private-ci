"""Check frozen source integrity without weakening live Rust formatting."""

import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from format_test_support import copy_formatter_archive_fixture
from format_test_support import read_formatter_fixture_bytes


SPEC = importlib.util.spec_from_file_location(
    "repo_format_frozen_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)


class FrozenSourceFormattingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="frozen-format-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        archive_members = FMT._read_original_evidence_archive()
        snapshot = FMT.verified_frozen_snapshot_paths()
        for relative in snapshot | FMT.verified_verbatim_fixture_paths():
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(
                read_formatter_fixture_bytes(FMT, relative, archive_members)
            )
        copy_formatter_archive_fixture(FMT, self.root)
        patcher = patch.object(FMT, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.manifest = next(iter(FMT.FROZEN_SOURCE_SNAPSHOTS))
        self.archive_binding = FMT.FROZEN_SOURCE_ARCHIVES[self.manifest]
        self.parts_manifest = self.archive_binding["parts_manifest"]
        parts = json.loads((self.root / self.parts_manifest).read_bytes())
        self.archive_part = (
            Path(self.parts_manifest).parent / parts["parts"][0]["path"]
        ).as_posix()
        self.expanded_paths = []
        if not (self.root / self.manifest).exists():
            # The production checkout remains archived. The original expanded
            # identity checks use only an isolated temporary fixture.
            data = b"".join(
                (
                    self.root / Path(self.parts_manifest).parent / entry["path"]
                ).read_bytes()
                for entry in parts["parts"]
            )
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for name in archive.namelist():
                    if name != Path(self.manifest).name and not name.startswith(
                        "repo_audit/main_src/"
                    ):
                        continue
                    target = self.root / Path(self.manifest).parent / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(name))
                    self.expanded_paths.append(target)
            snapshot = FMT.verified_frozen_snapshot_paths()
        self.source = next(
            path
            for path in sorted(snapshot)
            if path.startswith(
                str(Path(self.manifest).parent) + "/repo_audit/main_src/"
            )
            and path.endswith(".rs")
        )
        document = json.loads((self.root / self.manifest).read_bytes())
        self.bundled_source = next(
            (Path(self.manifest).parent / path).as_posix()
            for path, entry in document["files"].items()
            if path.startswith("repo_audit/main_src/")
            and path.endswith(".rs")
            and entry["storage"] != "browsable"
        )

    def assert_rejected(self):
        for check in (False, True):
            with self.subTest(check=check, scope="changed"):
                with self.assertRaises(ValueError):
                    FMT.scoped_formatter_groups([self.source], check=check)
            with self.subTest(check=check, scope="all"):
                with self.assertRaises(ValueError):
                    FMT.formatter_groups(check=check)

    def test_exact_partial_historical_workspace_is_verified_without_rewriting(self):
        before = {
            path: (self.root / path).read_bytes()
            for path in FMT.verified_frozen_snapshot_paths()
        }
        for check in (False, True):
            self.assertEqual(
                FMT.scoped_formatter_groups([self.source], check=check), ()
            )
        self.assertEqual(
            {path: (self.root / path).read_bytes() for path in before}, before
        )

    def test_live_qualification_workspace_keeps_real_rustfmt_failure(self):
        directory = self.root / "qualification" / "live"
        directory.mkdir(parents=True)
        (directory / "Cargo.toml").write_text(
            '[package]\nname="live"\nversion="0.1.0"\nedition="2021"\n'
        )
        source = directory / "lib.rs"
        source.write_text("pub fn live( ) {}\n")
        before = source.read_bytes()
        (group,) = FMT.scoped_formatter_groups(
            [self.source, "qualification/live/lib.rs"], check=True
        )
        self.assertEqual(len(group.commands), 1)
        self.assertEqual(group.commands[0].args[-1], str(source))
        result = FMT.run_formatter_group(group)
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertIn("pub fn live", result.output)
        self.assertEqual(source.read_bytes(), before)

    def test_new_rust_beneath_snapshot_prefix_is_not_exempt(self):
        relative = (
            str(Path(self.manifest).parent) + "/repo_audit/main_src/new_source.rs"
        )
        source = self.root / relative
        source.write_text("pub fn newly_added( ) {}\n")
        (group,) = FMT.scoped_formatter_groups([relative], check=True)
        self.assertEqual(group.commands[0].args[-1], str(source))
        result = FMT.run_formatter_group(group)
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertIn("pub fn newly_added", result.output)

    def test_changed_or_missing_archived_source_fails_check_and_fix(self):
        source = self.root / self.source
        original = source.read_bytes()
        source.write_bytes(original + b"\n")
        self.assert_rejected()
        source.unlink()
        self.assert_rejected()
        source.write_bytes(original)
        self.assertIn(self.source, FMT.verified_frozen_snapshot_paths())

    def test_manifest_change_cannot_admit_another_file(self):
        path = self.root / self.manifest
        data = json.loads(path.read_bytes())
        data["files"]["repo_audit/main_src/another.rs"] = {
            "bytes": 0,
            "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "storage": "browsable",
        }
        path.write_text(json.dumps(data))
        self.assert_rejected()

    def test_missing_archive_manifest_is_not_an_empty_exemption(self):
        (self.root / self.manifest).unlink()
        (self.root / self.parts_manifest).unlink()
        self.assert_rejected()

    def test_archive_preserves_identity_without_restoring_the_old_workspace(self):
        self.assertTrue(self.expanded_paths)
        for path in self.expanded_paths:
            path.unlink()
        verified = FMT.verified_frozen_snapshot_paths()
        self.assertIn(self.parts_manifest, verified)
        self.assertIn(self.archive_part, verified)
        self.assertNotIn(self.manifest, verified)
        self.assertTrue(all(not path.exists() for path in self.expanded_paths))
        self.assertEqual(
            FMT.scoped_formatter_groups([self.parts_manifest], check=True), ()
        )

    def test_changed_or_missing_archive_piece_fails_check_and_fix(self):
        path = self.root / self.archive_part
        original = path.read_bytes()
        path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        self.assert_rejected()
        path.unlink()
        self.assert_rejected()
        path.write_bytes(original)
        self.assertIn(self.archive_part, FMT.verified_frozen_snapshot_paths())

    def test_archive_inventory_and_transport_catalog_remain_exact_inputs(self):
        for relative in (self.archive_binding["inventory"], self.parts_manifest):
            with self.subTest(relative=relative):
                path = self.root / relative
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.assert_rejected()
                path.unlink()
                self.assert_rejected()
                path.write_bytes(original)

    def test_archived_storage_retains_the_original_checkpoint_binding(self):
        bindings = dict(FMT.FROZEN_SOURCE_SNAPSHOTS)
        _, size, prefix = bindings[self.manifest]
        bindings[self.manifest] = ("0" * 64, size, prefix)
        with patch.object(FMT, "FROZEN_SOURCE_SNAPSHOTS", bindings):
            self.assert_rejected()

    def test_manifest_and_source_symlinks_cannot_alias_frozen_input(self):
        for relative in (self.manifest, self.source):
            with self.subTest(relative=relative):
                path = self.root / relative
                original = path.read_bytes()
                retained = self.root / "retained-original"
                retained.write_bytes(original)
                path.unlink()
                try:
                    path.symlink_to(retained)
                except OSError as error:
                    path.write_bytes(original)
                    self.skipTest(f"host cannot create a test symlink: {error}")
                try:
                    self.assert_rejected()
                finally:
                    path.unlink()
                    path.write_bytes(original)
                    retained.unlink()

    def test_restored_bundled_source_still_requires_original_bytes(self):
        source = self.root / self.bundled_source
        self.assertFalse(source.exists())
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("pub fn replacement() {}\n")
        self.assert_rejected()

    def test_integrity_failure_stops_before_any_formatter_process(self):
        (self.root / self.source).write_text("pub fn replacement() {}\n")
        for args in (["format.py", "--check"], ["format.py", "--all", "--check"]):
            with self.subTest(args=args):
                with (
                    patch.object(sys, "argv", args),
                    patch.object(FMT, "changed_paths", return_value=[self.source]),
                    patch.object(FMT, "run_formatter_group") as run,
                    self.assertRaises(SystemExit) as failure,
                ):
                    FMT.main()
                self.assertEqual(failure.exception.code, 2)
                run.assert_not_called()

    def test_recorded_standalone_rust_source_keeps_exact_execution_bytes(self):
        record = next(iter(FMT.FROZEN_EXECUTION_SOURCE_RECORDS))
        source = (Path(record).parent / "operator.rs").as_posix()
        before = {p: (self.root / p).read_bytes() for p in (record, source)}
        self.assertEqual(
            json.loads(before[record])["final_source_hash"],
            FMT.hashlib.sha256(before[source]).hexdigest(),
        )
        for check in (False, True):
            self.assertEqual(FMT.scoped_formatter_groups([source], check=check), ())
        self.assertEqual({p: (self.root / p).read_bytes() for p in before}, before)

    def test_recorded_execution_or_source_drift_and_absence_fail_closed(self):
        record = next(iter(FMT.FROZEN_EXECUTION_SOURCE_RECORDS))
        source = (Path(record).parent / "operator.rs").as_posix()
        for relative in (record, source):
            with self.subTest(relative=relative):
                path = self.root / relative
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.assert_rejected()
                path.unlink()
                self.assert_rejected()
                path.write_bytes(original)
                self.assertIn(relative, FMT.verified_frozen_snapshot_paths())

    def test_new_rust_beside_recorded_source_is_not_exempt(self):
        record = next(iter(FMT.FROZEN_EXECUTION_SOURCE_RECORDS))
        relative = (Path(record).parent / "new_live.rs").as_posix()
        source = self.root / relative
        source.write_text("pub fn newly_added( ) {}\n")
        (group,) = FMT.scoped_formatter_groups([relative], check=True)
        self.assertEqual(group.commands[0].args[-1], str(source))
        result = FMT.run_formatter_group(group)
        self.assertNotEqual(result.returncode, 0, result.output)
        self.assertIn("pub fn newly_added", result.output)

    def catalog_sources(self):
        for relative, (
            _,
            _,
            source_root,
            records_key,
            filename_key,
        ) in FMT.FROZEN_RUST_SOURCE_CATALOGS.items():
            document = json.loads((self.root / relative).read_bytes())
            records = document[records_key]
            entries = (
                records.items()
                if filename_key is None
                else ((entry[filename_key], entry) for entry in records)
            )
            sources = [
                (Path(source_root) / name).as_posix()
                for name, _ in entries
                if name.endswith(".rs")
            ]
            self.assertTrue(sources, relative)
            yield relative, source_root, sources

    def test_all_original_catalog_sources_keep_exact_archived_bytes(self):
        sources = {
            source for _, _, entries in self.catalog_sources() for source in entries
        }
        before = {path: (self.root / path).read_bytes() for path in sources}
        self.assertEqual(len(FMT.FROZEN_RUST_SOURCE_CATALOGS), 12)
        self.assertEqual(len(sources), 98)
        for check in (False, True):
            self.assertEqual(
                FMT.scoped_formatter_groups(sorted(sources), check=check), ()
            )
        self.assertEqual(
            {path: (self.root / path).read_bytes() for path in sources}, before
        )

    def test_each_original_catalog_and_source_drift_or_absence_is_rejected(self):
        for relative, _, sources in list(self.catalog_sources()):
            for selected in (relative, sources[0]):
                with self.subTest(catalog=relative, selected=selected):
                    path = self.root / selected
                    original = path.read_bytes()
                    path.write_bytes(original + b"\n")
                    self.assert_rejected()
                    path.unlink()
                    self.assert_rejected()
                    path.write_bytes(original)
        self.assertTrue(FMT.verified_frozen_snapshot_paths())

    def test_each_catalog_retains_real_rustfmt_for_new_unlisted_source(self):
        for relative, source_root, _ in self.catalog_sources():
            with self.subTest(catalog=relative):
                directory = self.root / source_root / "new_live_source"
                directory.mkdir(parents=True, exist_ok=True)
                (directory / "Cargo.toml").write_text(
                    '[package]\nname="new_live_source"\nversion="0.1.0"\n'
                    'edition="2021"\n'
                )
                source = directory / "lib.rs"
                source.write_text("pub fn new_live_source( ) {}\n")
                original = source.read_bytes()
                path = source.relative_to(self.root).as_posix()
                (group,) = FMT.scoped_formatter_groups([path], check=True)
                self.assertEqual(len(group.commands), 1)
                self.assertEqual(group.commands[0].args[-1], str(source))
                result = FMT.run_formatter_group(group)
                self.assertNotEqual(result.returncode, 0, result.output)
                self.assertIn("pub fn new_live_source", result.output)
                self.assertEqual(source.read_bytes(), original)

    def test_catalog_and_source_aliases_do_not_bypass_original_identity(self):
        relative, _, sources = next(self.catalog_sources())
        for selected in (relative, sources[0]):
            with self.subTest(selected=selected):
                path = self.root / selected
                original = path.read_bytes()
                retained = self.root / "catalog-original-copy"
                retained.write_bytes(original)
                path.unlink()
                try:
                    path.symlink_to(retained)
                except OSError as error:
                    path.write_bytes(original)
                    self.skipTest(f"host cannot create a test symlink: {error}")
                try:
                    self.assert_rejected()
                finally:
                    path.unlink()
                    path.write_bytes(original)
                    retained.unlink()


if __name__ == "__main__":
    unittest.main()
