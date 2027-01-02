"""Exercise the exact inventory pair through the original whole-file entry."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = Path(".github/scripts/rust_consolidation_inventory_inputs.json.gz")
PIN = ARTIFACT.parent / "rust_consolidation_inventory.retained.json"


class RetainedInventoryEntryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="retained-file-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.repo = self.directory / "repository"
        self.local = self.repo / ARTIFACT
        self.local.parent.mkdir(parents=True)
        self.original_bytes = b"original complete evidence bytes\x00\xff\n"
        self.local.write_bytes(self.original_bytes)
        self.git("init", "-q")
        self.git("config", "user.name", "Retained file test")
        self.git("config", "user.email", "retained-file@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("add", ".")
        self.git("commit", "-qm", "Original complete evidence")
        self.original = self.git("rev-parse", "HEAD").strip().decode()
        self.pin = {
            "schema": "ordinary-evidence-file-local-git-v1",
            "source_commit": self.original,
            "path": ARTIFACT.as_posix(),
            "mode": "100644",
            "oid": self.git("hash-object", str(self.local)).strip().decode(),
            "bytes": len(self.original_bytes),
            "sha256": hashlib.sha256(self.original_bytes).hexdigest(),
        }
        self.write_pin()
        (self.repo / "scripts").mkdir()
        shutil.copyfile(
            ROOT / "scripts/restore_retained_file.py",
            self.repo / "scripts/restore_retained_file.py",
        )
        self.local.unlink()
        self.git("add", "-A")
        self.git("commit", "-qm", "Retain original evidence by complete identity")
        self.output = self.directory / "restored-evidence.tar.xz"

    def git(self, *args):
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        result = subprocess.run(
            ["git", "-C", str(self.repo), *args],
            env=environment,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout

    def write_pin(self):
        (self.repo / PIN).write_text(
            json.dumps(self.pin, indent=2) + "\n", encoding="utf-8"
        )

    def restore(self, *args, source=None, environment=None):
        return subprocess.run(
            [
                sys.executable,
                str((source or self.repo) / "scripts/restore_retained_file.py"),
                "--pin",
                PIN.as_posix(),
                "--output",
                str(self.output),
                *map(str, args),
            ],
            env=environment,
            capture_output=True,
            check=False,
        )

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(self.output.read_bytes(), self.original_bytes)
        self.assertEqual(result.stdout.decode().split()[0], self.pin["sha256"])

    def assert_refusal(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.output.exists())

    def source_export(self):
        archive = self.directory / "source.zip"
        with zipfile.ZipFile(archive, "w") as output:
            for path in self.repo.rglob("*"):
                relative = path.relative_to(self.repo)
                if path.is_file() and relative.parts[0] != ".git":
                    output.write(path, relative.as_posix())
        exported = self.directory / "export"
        with zipfile.ZipFile(archive) as source:
            source.extractall(exported)
        return exported

    def test_full_local_history_restores_exact_bytes_without_moving_refs(self):
        before = self.git("show-ref")
        self.assertNotEqual(
            self.git("rev-parse", "HEAD").strip().decode(), self.original
        )
        self.assert_success(self.restore())
        self.assertEqual(self.git("show-ref"), before)

    def test_existing_complete_file_needs_no_git(self):
        self.local.write_bytes(self.original_bytes)
        shutil.rmtree(self.repo / ".git")
        self.assert_success(self.restore(environment=dict(os.environ, PATH="")))

    def test_source_zip_refuses_missing_history_then_accepts_explicit_repository(self):
        exported = self.source_export()
        self.assert_refusal(self.restore(source=exported))
        self.assert_success(
            self.restore("--source-repository", self.repo, source=exported)
        )

    def test_source_zip_accepts_original_file_without_git(self):
        exported = self.source_export()
        original = self.directory / "saved-original"
        original.write_bytes(self.original_bytes)
        self.assert_success(
            self.restore(
                "--artifact-file",
                original,
                source=exported,
                environment=dict(os.environ, PATH=""),
            )
        )

    def test_shallow_checkout_requires_explicit_complete_input(self):
        shallow = self.directory / "shallow"
        self.git(
            "clone", "-q", "--depth=1", "--no-local", self.repo.as_uri(), str(shallow)
        )
        check = subprocess.run(
            ["git", "-C", str(shallow), "rev-parse", "--is-shallow-repository"],
            capture_output=True,
            check=False,
        )
        self.assertEqual((check.returncode, check.stdout.strip()), (0, b"true"))
        self.assert_refusal(self.restore(source=shallow))
        self.assert_success(
            self.restore("--source-repository", self.repo, source=shallow)
        )

    def test_corrupt_existing_file_never_falls_back(self):
        original = self.directory / "saved-original"
        original.write_bytes(self.original_bytes)
        self.local.write_bytes(b"corrupt local evidence")
        for args in [
            (),
            ("--source-repository", self.repo),
            ("--artifact-file", original),
        ]:
            with self.subTest(args=args):
                self.assert_refusal(self.restore(*args))

    def test_wrong_tree_path_mode_or_object_refuses_output(self):
        baseline = dict(self.pin)
        replacements = {
            "path": ARTIFACT.with_name("other.tar.xz").as_posix(),
            "mode": "100755",
            "oid": self.original,
        }
        for key, value in replacements.items():
            with self.subTest(field=key):
                self.pin = dict(baseline, **{key: value})
                self.write_pin()
                self.assert_refusal(self.restore())

    def test_wrong_size_or_digest_refuses_complete_original_bytes(self):
        baseline = dict(self.pin)
        for key, value in [
            ("bytes", len(self.original_bytes) + 1),
            ("sha256", "0" * 64),
        ]:
            with self.subTest(field=key):
                self.pin = dict(baseline, **{key: value})
                self.write_pin()
                self.assert_refusal(self.restore())

    def test_missing_commit_or_blob_never_creates_output(self):
        self.pin["source_commit"] = "0" * 40
        self.write_pin()
        self.assert_refusal(self.restore())
        self.pin["source_commit"] = self.original
        self.write_pin()
        oid = self.pin["oid"]
        (self.repo / ".git/objects" / oid[:2] / oid[2:]).unlink()
        self.assert_refusal(self.restore())

    def test_blob_is_not_accepted_as_retained_source_commit(self):
        self.pin["source_commit"] = self.pin["oid"]
        self.write_pin()
        self.assert_refusal(self.restore())

    def test_replace_refs_and_inherited_git_environment_cannot_redirect_input(self):
        fake = self.directory / "replacement"
        fake.write_bytes(b"different complete bytes")
        oid = self.git("hash-object", "-w", str(fake)).strip().decode()
        self.git("replace", self.pin["oid"], oid)
        self.assert_success(
            self.restore(
                environment=dict(os.environ, GIT_DIR=str(self.directory / "missing"))
            )
        )

    def test_existing_output_is_never_overwritten(self):
        self.output.write_bytes(b"existing output")
        self.assertNotEqual(self.restore().returncode, 0)
        self.assertEqual(self.output.read_bytes(), b"existing output")

    def test_corrupt_or_missing_explicit_file_refuses_output(self):
        saved = self.directory / "saved-original"
        self.assert_refusal(self.restore("--artifact-file", saved))
        saved.write_bytes(b"wrong bytes")
        self.assert_refusal(self.restore("--artifact-file", saved))

    def test_existing_nonregular_path_does_not_trigger_history_fallback(self):
        self.local.mkdir()
        self.assert_refusal(self.restore())

    def test_inventory_pin_aliases_do_not_widen_accepted_repository_paths(self):
        for pin in [
            ".github/./scripts/rust_consolidation_inventory.retained.json",
            ".github/scripts/retained_file.json",
            ".github/scripts/../scripts/rust_consolidation_inventory.retained.json",
        ]:
            with self.subTest(pin=pin):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(self.repo / "scripts/restore_retained_file.py"),
                        "--pin",
                        pin,
                        "--output",
                        str(self.output),
                    ],
                    capture_output=True,
                    check=False,
                )
                self.assert_refusal(result)

    def test_qualification_pin_cannot_select_the_special_inventory_input(self):
        other = self.repo / "qualification/ordinary/retained_file.json"
        other.parent.mkdir(parents=True)
        other.write_text(json.dumps(self.pin), encoding="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                str(self.repo / "scripts/restore_retained_file.py"),
                "--pin",
                "qualification/ordinary/retained_file.json",
                "--output",
                str(self.output),
            ],
            capture_output=True,
            check=False,
        )
        self.assert_refusal(result)


if __name__ == "__main__":
    unittest.main()
