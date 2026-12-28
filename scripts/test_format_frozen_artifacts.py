"""Verify sealed historical source never becomes a formatter input."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import runpy
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "repo_format_frozen_target", Path(__file__).with_name("format.py")
)
FMT = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FMT
SPEC.loader.exec_module(FMT)
SOURCE_ROOT = FMT.REPO_ROOT
RAW_EVIDENCE = runpy.run_path(str(SOURCE_ROOT / FMT.RAW_EVIDENCE_RESTORER))


class FrozenArtifactFixture:
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="sealed formatter ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        patcher = patch.object(FMT, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        # Reproduce the immutable test-input inventory in this real Git fixture.
        for relative in dict.fromkeys(
            (
                *FMT.VERBATIM_FIXTURES,
                *FMT.ORIGINAL_EVIDENCE_FILES,
            )
        ):
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            original = SOURCE_ROOT / relative
            if relative == FMT.SEALED_READER_RUST and not original.exists():
                sha256, size = FMT.ORIGINAL_EVIDENCE_FILES[relative]
                destination.write_bytes(
                    RAW_EVIDENCE["read_verified"](SOURCE_ROOT, relative, size, sha256)
                )
            else:
                shutil.copy2(original, destination)
        self.git("init", "-q")
        self.git("config", "user.name", "Frozen Artifact Test")
        self.git("config", "user.email", "frozen@localhost")
        self.write("README.md", "base\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.artifact = "qualification/evidence/attempt_01/source/old.rs"
        self.source = b'pub fn old(x: Option<i32>) { if let Some(y)=x && y>0 { println!("{y}"); } }\n'
        self.write(self.artifact, self.source)
        self.seal()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True)

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode() if isinstance(data, str) else data)
        return path

    def entry(self, path=None):
        path = path or self.artifact
        data = (self.root / path).read_bytes()
        return {
            "path": path,
            "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha1": hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest(),
            "reason": "Immutable source captured before the recorded attempt.",
        }

    def seal(self, entries=None):
        document = {
            "schema": "hepta.format-frozen-rust.v1",
            "entries": [self.entry()] if entries is None else entries,
        }
        self.write(
            ".github/format-frozen-artifacts.json",
            json.dumps(document, indent=2) + "\n",
        )

    def active_source(self):
        self.write(
            "qualification/active/Cargo.toml",
            '[package]\nname="active"\nversion="0.0.0"\nedition="2024"\n',
        )
        return self.write(
            "qualification/active/src/lib.rs", "pub fn active( ) -> i32 { 1 }\n"
        )


class FrozenArtifactScopeTests(FrozenArtifactFixture, unittest.TestCase):
    def test_committed_sealed_snapshot_is_not_formatted_across_base(self):
        active = self.active_source()
        self.git("add", ".")
        self.git("commit", "-qm", "add an archive and active research")
        (group,) = FMT.scoped_formatter_groups(
            FMT.changed_paths(self.base), check=False, base=self.base
        )
        self.assertEqual(group.name, "Rust")
        self.assertEqual(len(group.commands), 1)
        self.assertEqual(group.commands[0].args[-1], str(active))
        self.assertEqual(group.commands[0].args[1:3], ("--edition", "2024"))
        self.assertEqual((self.root / self.artifact).read_bytes(), self.source)

    def test_changed_bytes_fail_before_any_formatter_runs(self):
        self.write(self.artifact, self.source + b"// later edit\n")
        with (
            patch.object(sys, "argv", ["format.py", "--check", "--base", self.base]),
            patch.object(FMT, "run_formatter_group") as runner,
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as failure,
        ):
            FMT.main()
        self.assertEqual(failure.exception.code, 2)
        runner.assert_not_called()

    def test_deleted_sealed_source_is_not_silently_dropped(self):
        self.git("add", ".")
        self.git("commit", "-qm", "seal")
        (self.root / self.artifact).unlink()
        self.assertNotIn(self.artifact, FMT.changed_paths())
        with self.assertRaisesRegex(ValueError, "cannot read frozen"):
            FMT.scoped_formatter_groups(FMT.changed_paths(), check=True)

    def test_changed_rustfmt_configuration_preserves_exact_archive_exclusion(self):
        active = self.active_source()
        self.write("qualification/rustfmt.toml", 'edition = "2024"\n')
        (group,) = FMT.scoped_formatter_groups(
            ["qualification/rustfmt.toml"], check=True
        )
        self.assertEqual(
            [command.args[-1] for command in group.commands], [str(active)]
        )

    def test_full_repository_gate_still_checks_sealed_integrity(self):
        self.write(self.artifact, self.source + b" ")
        with (
            patch.object(sys, "argv", ["format.py", "--all", "--check"]),
            patch.object(FMT, "run_formatter_group") as runner,
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as failure,
        ):
            FMT.main()
        self.assertEqual(failure.exception.code, 2)
        runner.assert_not_called()

    def test_missing_manifest_cannot_disable_the_gate(self):
        (self.root / ".github/format-frozen-artifacts.json").unlink()
        with self.assertRaisesRegex(ValueError, "invalid frozen formatting manifest"):
            FMT.scoped_formatter_groups([], check=True)

    def test_active_cargo_source_cannot_be_exempted(self):
        active = self.active_source().relative_to(self.root).as_posix()
        self.seal([self.entry(active)])
        with self.assertRaisesRegex(ValueError, "active Cargo source"):
            FMT.scoped_formatter_groups([active], check=True)

    def test_manifest_rejects_duplicates_globs_traversal_and_product_paths(self):
        for path in (
            "qualification/**/*.rs",
            "qualification/evidence/../old.rs",
            "codex-rs/product/src/lib.rs",
            "/qualification/old.rs",
            "qualification//old.rs",
            "qualification\\old.rs",
        ):
            with self.subTest(path=path):
                entry = self.entry()
                entry["path"] = path
                self.seal([entry])
                with self.assertRaises(ValueError):
                    FMT.scoped_formatter_groups([], check=True)
        self.seal([self.entry(), self.entry()])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            FMT.scoped_formatter_groups([], check=True)

    def test_manifest_requires_both_recorded_digests(self):
        for field, width in (("sha256", 64), ("git_blob_sha1", 40)):
            with self.subTest(field=field):
                entry = self.entry()
                entry[field] = "0" * width
                self.seal([entry])
                with self.assertRaisesRegex(ValueError, "sealed artifact changed"):
                    FMT.scoped_formatter_groups([], check=True)

    @unittest.skipUnless(hasattr(os, "symlink"), "requires file links")
    def test_sealed_file_and_parent_links_are_refused(self):
        artifact = self.root / self.artifact
        sibling = self.write("qualification/evidence/original.rs", self.source)
        artifact.unlink()
        artifact.symlink_to(sibling)
        with self.assertRaisesRegex(ValueError, "symlink"):
            FMT.scoped_formatter_groups([], check=True)
        artifact.unlink()
        os.link(sibling, artifact)
        with self.assertRaisesRegex(ValueError, "single-link"):
            FMT.scoped_formatter_groups([], check=True)
        artifact.unlink()
        artifact.write_bytes(self.source)
        directory = artifact.parent
        renamed = directory.with_name("source-moved")
        directory.rename(renamed)
        directory.symlink_to(renamed, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            FMT.scoped_formatter_groups([], check=True)


class RealFrozenRustfmtTests(FrozenArtifactFixture, unittest.TestCase):
    """Use the actual host formatter without repeating the scope cases."""

    @classmethod
    def setUpClass(cls):
        subprocess.run(["rustfmt", "--version"], check=True, capture_output=True)

    def test_real_cross_base_formats_active_source_and_preserves_archive(self):
        active = self.active_source()
        self.git("add", ".")
        self.git("commit", "-qm", "seal plus active source")
        groups = FMT.scoped_formatter_groups(
            FMT.changed_paths(self.base), check=False, base=self.base
        )
        self.assertEqual(len(groups), 1)
        result = FMT.run_formatter_group(groups[0])
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(active.read_bytes(), b"pub fn active() -> i32 {\n    1\n}\n")
        self.assertEqual((self.root / self.artifact).read_bytes(), self.source)


if __name__ == "__main__":
    unittest.main()
