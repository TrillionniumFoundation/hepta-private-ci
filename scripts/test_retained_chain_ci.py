"""Exercise the actual Chain CI evidence entry with local Git and source exports."""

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
import zlib


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = Path(
    "qualification/decentralized-learning-audit-20261129/followup-ci/chain1037-ci"
)
REBUILDER = ROOT / ARCHIVE / "rebuild_evidence.py"


def blob_oid(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


class RetainedChainCIEntryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="retained-evidence-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.repo = self.directory / "repository"
        self.archive = self.repo / ARCHIVE
        self.archive.mkdir(parents=True)
        self.parts = {
            "EVIDENCE.tar.xz.part000": b"original first evidence bytes\x00\n",
            "EVIDENCE.tar.xz.part001": b"original second evidence bytes\xff\n",
        }
        self.whole = b"".join(self.parts.values())
        self.manifest = {
            "schema": "chain1037-official-ci-evidence-v1",
            "archive": {
                "path": "EVIDENCE.tar.xz",
                "bytes": len(self.whole),
                "sha256": hashlib.sha256(self.whole).hexdigest(),
                "git_blob": blob_oid(self.whole),
            },
            "parts": [
                {
                    "path": name,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "git_blob": blob_oid(data),
                }
                for name, data in self.parts.items()
            ],
            "members": [{"path": "original-failure.log", "status": "failed"}],
        }
        (self.archive / "MANIFEST.json").write_text(
            json.dumps(self.manifest, indent=2) + "\n", encoding="utf-8"
        )
        for name, data in self.parts.items():
            (self.archive / name).write_bytes(data)
        self.git("init", "-q")
        self.git("config", "user.name", "Retained evidence test")
        self.git("config", "user.email", "retained-evidence@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("add", ".")
        self.git("commit", "-qm", "Original evidence")
        self.original = self.git("rev-parse", "HEAD").strip().decode()
        original_manifest = (self.archive / "MANIFEST.json").read_bytes()
        self.pin = {
            "schema": "chain1037-ci-evidence-local-git-v1",
            "source_commit": self.original,
            "manifest_blob": {
                "oid": self.git("hash-object", str(self.archive / "MANIFEST.json"))
                .strip()
                .decode(),
                "bytes": len(original_manifest),
                "sha256": hashlib.sha256(original_manifest).hexdigest(),
            },
            "parts": {
                name: self.git("hash-object", str(self.archive / name)).strip().decode()
                for name in self.parts
            },
        }
        self.write_pin()
        (self.repo / "scripts").mkdir()
        shutil.copyfile(
            ROOT / "scripts/retained_artifact.py",
            self.repo / "scripts/retained_artifact.py",
        )
        shutil.copyfile(REBUILDER, self.archive / "rebuild_evidence.py")
        for name in self.parts:
            (self.archive / name).unlink()
        self.git("add", "-A")
        self.git(
            "commit", "-qm", "Retain the original evidence by immutable local identity"
        )
        self.output = self.directory / "reconstructed.tar.xz"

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

    def remove_original_fixture_object(self, excluded):
        # Exercise a packed source; preserve every other native object exactly.
        self.git("repack", "-ad")
        records = self.git(
            "cat-file",
            "--batch-all-objects",
            "--batch-check=%(objectname) %(objecttype)",
        ).splitlines()
        self.assertIn(excluded.encode() + b" blob", records)
        replacement = self.directory / "incomplete-object-store"
        replacement.mkdir()
        for record in records:
            object_id, kind = record.decode().split()
            if object_id == excluded:
                continue
            data = self.git("cat-file", kind, object_id)
            encoded = kind.encode() + b" " + str(len(data)).encode() + b"\0" + data
            self.assertEqual(hashlib.sha1(encoded).hexdigest(), object_id)
            path = replacement / object_id[:2] / object_id[2:]
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(zlib.compress(encoded))
        objects = self.repo / ".git/objects"
        objects.rename(self.directory / "complete-original-object-store")
        replacement.rename(objects)
        missing = self.git("rev-list", "--objects", "--missing=print", self.original)
        self.assertEqual(
            [line for line in missing.splitlines() if line.startswith(b"?")],
            [b"?" + excluded.encode()],
        )

    def write_pin(self):
        (self.archive / "retained_git.json").write_text(
            json.dumps(self.pin, indent=2) + "\n", encoding="utf-8"
        )

    def rebuild(self, *args, source=None, environment=None):
        script = (source or self.repo) / ARCHIVE / "rebuild_evidence.py"
        return subprocess.run(
            [
                sys.executable,
                str(script),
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
        self.assertEqual(self.output.read_bytes(), self.whole)
        self.assertEqual(
            result.stdout.decode().split()[0], self.manifest["archive"]["sha256"]
        )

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

    def test_pinned_original_parts_survive_a_different_current_head(self):
        refs_before = self.git("show-ref")
        self.assertNotEqual(
            self.git("rev-parse", "HEAD").strip().decode(), self.original
        )
        self.assert_success(self.rebuild())
        self.assertEqual(self.git("show-ref"), refs_before)

    def test_original_all_local_entry_needs_neither_git_nor_pin_nor_helper(self):
        for name, data in self.parts.items():
            (self.archive / name).write_bytes(data)
        shutil.rmtree(self.repo / ".git")
        shutil.rmtree(self.repo / "scripts")
        (self.archive / "retained_git.json").unlink()
        environment = dict(os.environ, PATH="")
        self.assert_success(self.rebuild(environment=environment))

    def test_source_zip_uses_an_explicit_complete_local_repository(self):
        exported = self.source_export()
        self.assert_refusal(self.rebuild(source=exported))
        self.assert_success(
            self.rebuild("--source-repository", self.repo, source=exported)
        )

    def test_source_zip_can_use_complete_original_parts_without_git(self):
        exported = self.source_export()
        parts = self.directory / "parts"
        parts.mkdir()
        for name, data in self.parts.items():
            (parts / name).write_bytes(data)
        shutil.rmtree(exported / "scripts")
        environment = dict(os.environ, PATH="")
        self.assert_success(
            self.rebuild("--parts-dir", parts, source=exported, environment=environment)
        )

    def test_depth_one_checkout_refuses_missing_history_and_accepts_explicit_source(
        self,
    ):
        shallow = self.directory / "shallow"
        self.git(
            "clone", "-q", "--depth=1", "--no-local", self.repo.as_uri(), str(shallow)
        )
        state = subprocess.run(
            ["git", "-C", str(shallow), "rev-parse", "--is-shallow-repository"],
            capture_output=True,
            check=False,
        )
        self.assertEqual((state.returncode, state.stdout.strip()), (0, b"true"))
        self.assert_refusal(self.rebuild(source=shallow))
        self.assert_success(
            self.rebuild("--source-repository", self.repo, source=shallow)
        )

    def test_corrupt_existing_part_never_falls_back_to_retained_git(self):
        (self.archive / next(iter(self.parts))).write_bytes(b"corrupt local bytes")
        self.assert_refusal(self.rebuild())
        parts = self.directory / "valid-external-parts"
        parts.mkdir()
        for name, data in self.parts.items():
            (parts / name).write_bytes(data)
        self.assert_refusal(self.rebuild("--parts-dir", parts))

    def test_existing_output_is_not_overwritten(self):
        self.output.write_bytes(b"preexisting output")
        result = self.rebuild()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.output.read_bytes(), b"preexisting output")

    def test_changed_manifest_or_wrong_tree_object_is_refused(self):
        manifest_path = self.archive / "MANIFEST.json"
        original_bytes = manifest_path.read_bytes()
        changed = json.loads(original_bytes)
        changed["members"][0]["status"] = "passed"
        manifest_path.write_text(json.dumps(changed), encoding="utf-8")
        self.assert_refusal(self.rebuild())
        manifest_path.write_bytes(original_bytes)
        self.pin["parts"][next(iter(self.parts))] = self.pin["manifest_blob"]["oid"]
        self.write_pin()
        self.assert_refusal(self.rebuild())

    def test_absent_retained_commit_or_blob_does_not_create_output(self):
        original_pin = self.pin["source_commit"]
        self.pin["source_commit"] = "0" * 40
        self.write_pin()
        self.assert_refusal(self.rebuild())
        self.pin["source_commit"] = original_pin
        self.write_pin()
        oid = self.pin["parts"][next(iter(self.parts))]
        self.remove_original_fixture_object(oid)
        self.assert_refusal(self.rebuild())

    def test_git_environment_and_replace_refs_do_not_redirect_pinned_bytes(self):
        fake = self.directory / "replacement"
        fake.write_bytes(b"replacement object")
        fake_oid = self.git("hash-object", "-w", str(fake)).strip().decode()
        old_oid = self.pin["parts"][next(iter(self.parts))]
        self.git("replace", old_oid, fake_oid)
        environment = dict(os.environ, GIT_DIR=str(self.directory / "absent-git"))
        self.assert_success(self.rebuild(environment=environment))

    def test_incomplete_or_corrupt_external_parts_preserve_refusal(self):
        parts = self.directory / "incomplete-parts"
        parts.mkdir()
        self.assert_refusal(self.rebuild("--parts-dir", parts))
        for name in self.parts:
            (parts / name).write_bytes(b"corrupt")
        self.assert_refusal(self.rebuild("--parts-dir", parts))

    def test_dangling_local_part_is_not_treated_as_a_retired_part(self):
        (self.archive / next(iter(self.parts))).symlink_to(
            self.directory / "absent-part"
        )
        self.assert_refusal(self.rebuild())
        parts = self.directory / "original-parts"
        parts.mkdir()
        for name, data in self.parts.items():
            (parts / name).write_bytes(data)
        self.assert_refusal(self.rebuild("--parts-dir", parts))

    def test_part_order_and_whole_archive_git_identity_are_checked(self):
        for name, data in self.parts.items():
            (self.archive / name).write_bytes(data)
        changed = json.loads(json.dumps(self.manifest))
        changed["parts"].reverse()
        (self.archive / "MANIFEST.json").write_text(json.dumps(changed))
        self.assert_refusal(self.rebuild())
        changed = json.loads(json.dumps(self.manifest))
        changed["archive"]["git_blob"] = "0" * 40
        (self.archive / "MANIFEST.json").write_text(json.dumps(changed))
        self.assert_refusal(self.rebuild())

    def test_schema_duplicate_and_nonbasename_parts_are_rejected(self):
        self.pin["schema"] = "ordinary-evidence-local-git-v1"
        self.write_pin()
        self.assert_refusal(self.rebuild())
        for name, data in self.parts.items():
            (self.archive / name).write_bytes(data)
        for mutation in ("schema", "duplicate", "parent"):
            changed = json.loads(json.dumps(self.manifest))
            if mutation == "schema":
                changed["schema"] = "different-manifest"
            elif mutation == "duplicate":
                changed["parts"].append(changed["parts"][0])
            else:
                changed["parts"][0]["path"] = "../outside.part"
            (self.archive / "MANIFEST.json").write_text(json.dumps(changed))
            self.assert_refusal(self.rebuild())


if __name__ == "__main__":
    unittest.main()
