"""Exercise complete local snapshot recovery through the actual command-line entry."""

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
PREFIX = Path("qualification/retained-tree-fixture")
PIN = PREFIX / "retained_tree.json"


def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "oid": hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest(),
    }


class RetainedTreeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self.environment.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0",
        )
        self.git("init", "-q")
        self.git("config", "user.name", "Retained tree fixture")
        self.git("config", "user.email", "retained-tree@example.invalid")
        (self.repo / "scripts").mkdir()
        for name in ("restore_retained_tree.py", "restore_retained_file.py"):
            shutil.copyfile(ROOT / "scripts" / name, self.repo / "scripts" / name)
        self.originals = {
            "a/source/helper.py": b"# A retained helper; the restorer must not execute it.\n",
            "a/inputs/one.json.gz": b"\x1f\x8bopaque stored input, deliberately not a gzip stream\0",
            "a/inputs/two.zip": b"PKopaque stored input, deliberately not a ZIP archive\0",
            "b/alias.json.gz": b"\x1f\x8bopaque stored input, deliberately not a gzip stream\0",
            "b/README.md": b"The historical reader uses ../a/inputs/*.\n",
            "b/run.sh": b"#!/bin/sh\nexit 0\n",
        }
        for name, data in self.originals.items():
            target = self.repo / PREFIX / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o755 if name == "b/run.sh" else 0o644)
        for name in ("README.md", "SOURCE_RETENTION.json"):
            (self.repo / PREFIX / name).write_bytes(b"original root metadata\n")
        self.git("add", ".")
        # Git's executable bit is explicit even on filesystems without POSIX modes.
        self.git("update-index", "--chmod=+x", (PREFIX / "b/run.sh").as_posix())
        self.git("commit", "-qm", "Original complete snapshot")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        self.pin = {
            "schema": "retained-tree-local-git-v1",
            "source_commit": self.commit,
            "path": PREFIX.as_posix(),
            "excluded_source_paths": ["README.md", "SOURCE_RETENTION.json"],
            "file_count": len(self.originals),
            "total_bytes": sum(map(len, self.originals.values())),
            "files": [
                {
                    "path": name,
                    "mode": "100755" if name == "b/run.sh" else "100644",
                    **identity(data),
                }
                for name, data in sorted(self.originals.items())
            ],
        }
        self.write_pin()
        self.output = self.base / "restored"

    def git(self, *args, root=None, data=None):
        result = subprocess.run(
            ["git", "-C", str(root or self.repo), *args],
            input=data,
            env=self.environment,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout

    def write_pin(self, root=None):
        (root or self.repo).joinpath(PIN).write_text(
            json.dumps(self.pin, indent=2) + "\n"
        )

    def cli(self, *extra, root=None, environment=None, pin=PIN):
        source = root or self.repo
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(source / "scripts/restore_retained_tree.py"),
                "--pin",
                pin.as_posix(),
                "--output",
                str(self.output),
                *map(str, extra),
            ],
            env=environment or self.environment,
            capture_output=True,
            check=False,
        )

    def assert_restored(self, result):
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        report = json.loads(result.stdout)
        self.assertEqual(report["source_commit"], self.commit)
        self.assertEqual(report["files"], len(self.originals))
        self.assertEqual(report["bytes"], sum(map(len, self.originals.values())))
        self.assertEqual(report["payload_extractions"], 0)
        self.assertEqual(report["payload_executions"], 0)
        actual = {
            path.relative_to(self.output).as_posix()
            for path in self.output.rglob("*")
            if path.is_file()
        }
        self.assertEqual(actual, set(self.originals))
        for name, data in self.originals.items():
            self.assertEqual((self.output / name).read_bytes(), data)
            if os.name == "posix":
                self.assertEqual(
                    bool((self.output / name).stat().st_mode & 0o111),
                    name == "b/run.sh",
                )
        return report

    def assert_refused_before_output(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Cannot restore retained tree:", result.stderr)
        self.assertFalse(self.output.exists())

    def remove_inputs(self):
        names = [name for name in self.originals if name.endswith((".gz", ".zip"))]
        for name in names:
            (self.repo / PREFIX / name).unlink()
        return names

    def test_complete_local_snapshot_needs_no_git_repository(self):
        shutil.rmtree(self.repo / ".git")
        report = self.assert_restored(self.cli())
        self.assertEqual(
            report["origins"], {"current_files": 6, "stored_files": 0, "git_files": 0}
        )

    def test_missing_files_use_original_commit_and_preserve_aliases(self):
        names = self.remove_inputs()
        report = self.assert_restored(self.cli())
        self.assertEqual(report["origins"]["git_files"], len(names))
        self.assertEqual(
            (self.output / "a/inputs/one.json.gz").read_bytes(),
            (self.output / "b/alias.json.gz").read_bytes(),
        )

    def test_packed_objects_are_recovered_without_loose_object_assumptions(self):
        self.git("gc", "--prune=now")
        self.remove_inputs()
        self.assert_restored(self.cli())

    def test_source_zip_uses_explicit_original_stored_root(self):
        stored = self.base / "stored"
        shutil.copytree(self.repo, stored, ignore=shutil.ignore_patterns(".git"))
        self.remove_inputs()
        archive = self.base / "synthetic-source.zip"
        with zipfile.ZipFile(archive, "w") as output:
            for path in self.repo.rglob("*"):
                if path.is_file() and ".git" not in path.relative_to(self.repo).parts:
                    output.write(path, path.relative_to(self.repo).as_posix())
        source = self.base / "source-zip"
        with zipfile.ZipFile(archive) as source_archive:
            source_archive.extractall(source)
        report = self.assert_restored(self.cli("--stored-root", stored, root=source))
        self.assertEqual(report["origins"]["stored_files"], 3)
        self.assertFalse((source / ".git").exists())

    def test_shallow_source_refuses_then_accepts_explicit_complete_repository(self):
        self.remove_inputs()
        self.git("add", "-A")
        self.git("commit", "-qm", "Retired local payloads with original pin")
        shallow = self.base / "shallow"
        self.git(
            "clone", "-q", "--depth=1", self.repo.as_uri(), str(shallow), root=self.base
        )
        self.assertTrue((shallow / ".git/shallow").is_file())
        failed = self.cli(root=shallow)
        self.assert_refused_before_output(failed)
        self.assertIn(b"no fetch was attempted", failed.stderr)
        self.assert_restored(self.cli("--source-repository", self.repo, root=shallow))

    def test_existing_bad_bytes_do_not_fall_back_to_original_git(self):
        (self.repo / PREFIX / "a/inputs/one.json.gz").write_bytes(b"damaged")
        self.assert_refused_before_output(self.cli())

    def test_explicit_stored_root_corruption_does_not_fall_back_to_git(self):
        stored = self.base / "stored"
        shutil.copytree(self.repo / PREFIX, stored / PREFIX)
        self.remove_inputs()
        (stored / PREFIX / "a/inputs/one.json.gz").write_bytes(b"damaged")
        self.assert_refused_before_output(self.cli("--stored-root", stored))

    def test_existing_output_is_not_overwritten(self):
        self.output.mkdir()
        marker = self.output / "owned-by-someone-else"
        marker.write_bytes(b"preserve")
        result = self.cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(marker.read_bytes(), b"preserve")
        self.assertEqual(list(self.output.iterdir()), [marker])

    def test_missing_git_blob_is_rejected_using_an_actual_incomplete_odb(self):
        partial = self.base / "partial.git"
        partial.mkdir()
        self.git("init", "--bare", "-q", root=partial)
        objects = (
            self.git("rev-list", "--objects", "--no-object-names", self.commit)
            .decode()
            .splitlines()
        )
        for oid in objects:
            kind = self.git("cat-file", "-t", oid).decode().strip()
            if kind not in ("commit", "tree"):
                continue
            raw = self.git("cat-file", kind, oid)
            copied = (
                self.git(
                    "hash-object", "-t", kind, "-w", "--stdin", root=partial, data=raw
                )
                .decode()
                .strip()
            )
            self.assertEqual(copied, oid)
        self.remove_inputs()
        result = self.cli("--source-repository", partial)
        self.assert_refused_before_output(result)
        self.assertIn(b"blob is missing", result.stderr)

    def test_original_tree_mode_is_checked_before_git_recovery(self):
        self.remove_inputs()
        self.pin["files"][0]["mode"] = "100755"
        self.write_pin()
        self.assert_refused_before_output(self.cli())

    def test_original_tree_membership_is_checked_before_git_recovery(self):
        self.remove_inputs()
        self.pin["excluded_source_paths"] = []
        self.write_pin()
        result = self.cli()
        self.assert_refused_before_output(result)
        self.assertIn(b"tree membership mismatch", result.stderr)

    def test_manifest_rejects_unsafe_ambiguous_or_incomplete_members(self):
        original = json.loads(json.dumps(self.pin))
        cases = (
            ("schema", lambda p: p.update(schema="other")),
            ("unknown", lambda p: p.update(unknown=True)),
            ("count", lambda p: p.update(file_count=True)),
            ("total", lambda p: p.update(total_bytes=p["total_bytes"] + 1)),
            ("traversal", lambda p: p["files"][0].update(path="../escape")),
            ("absolute", lambda p: p["files"][0].update(path="/escape")),
            ("newline", lambda p: p["files"][0].update(path="a\nfile")),
            ("duplicate", lambda p: p["files"][1].update(path=p["files"][0]["path"])),
            ("parent", lambda p: p["files"][0].update(path="a")),
            ("mode", lambda p: p["files"][0].update(mode="120000")),
            ("length", lambda p: p["files"][0].update(bytes=False)),
            ("sha", lambda p: p["files"][0].update(sha256="a" * 63)),
        )
        for label, mutate in cases:
            with self.subTest(label=label):
                self.pin = json.loads(json.dumps(original))
                mutate(self.pin)
                self.write_pin()
                self.assert_refused_before_output(self.cli())

    def test_duplicate_json_fields_are_rejected(self):
        raw = json.dumps(self.pin)
        (self.repo / PIN).write_text('{"schema":"ignored",' + raw[1:])
        result = self.cli()
        self.assert_refused_before_output(result)
        self.assertIn(b"duplicate manifest field", result.stderr)

    def test_nonregular_current_input_never_falls_back(self):
        target = self.repo / PREFIX / "a/inputs/one.json.gz"
        target.unlink()
        target.mkdir()
        self.assert_refused_before_output(self.cli())
        target.rmdir()
        try:
            target.symlink_to(self.repo / PREFIX / "b/alias.json.gz")
        except OSError:
            self.skipTest("this platform does not permit symlink creation")
        self.assert_refused_before_output(self.cli())

    def test_inherited_git_overrides_do_not_redirect_the_fixed_source(self):
        self.remove_inputs()
        environment = dict(self.environment)
        environment.update(
            GIT_DIR=str(self.base / "wrong.git"),
            GIT_WORK_TREE=str(self.base / "wrong"),
            GIT_OBJECT_DIRECTORY=str(self.base / "wrong-objects"),
        )
        self.assert_restored(self.cli(environment=environment))

    def test_all_inputs_are_verified_before_any_output_and_modes_are_restored(self):
        last = self.repo / PREFIX / "b/run.sh"
        last.write_bytes(b"changed last member")
        self.assert_refused_before_output(self.cli())
        last.write_bytes(self.originals["b/run.sh"])
        last.chmod(0o644)
        self.assert_restored(self.cli())

    def contract_clock_window(self):
        prefix = Path("codex-rs/hepta-contracts/acceptance/2026-10-23-clock-window")
        shutil.copytree(self.repo / PREFIX, self.repo / prefix)
        (self.repo / prefix / "retained_tree.json").unlink()
        self.git("add", ".")
        self.git("update-index", "--chmod=+x", (prefix / "b/run.sh").as_posix())
        self.git("commit", "-qm", "Original Contracts clock window snapshot")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        self.pin["source_commit"] = self.commit
        self.pin["path"] = prefix.as_posix()
        pin = prefix / "retained_tree.json"
        (self.repo / pin).write_text(json.dumps(self.pin, indent=2) + "\n")
        return prefix, pin

    def test_contract_clock_window_restores_both_original_aliases_from_git(self):
        prefix, pin = self.contract_clock_window()
        for name in self.originals:
            if name.endswith((".gz", ".zip")):
                (self.repo / prefix / name).unlink()
        report = self.assert_restored(self.cli(pin=pin))
        self.assertEqual(report["origins"]["git_files"], 3)
        self.assertEqual(
            (self.output / "a/inputs/one.json.gz").read_bytes(),
            (self.output / "b/alias.json.gz").read_bytes(),
        )

    def test_contract_clock_window_source_zip_uses_exact_stored_root(self):
        prefix, pin = self.contract_clock_window()
        stored = self.base / "contracts-original"
        shutil.copytree(self.repo / prefix, stored / prefix)
        for name in self.originals:
            if name.endswith((".gz", ".zip")):
                (self.repo / prefix / name).unlink()
        shutil.rmtree(self.repo / ".git")
        report = self.assert_restored(self.cli("--stored-root", stored, pin=pin))
        self.assertEqual(report["origins"]["stored_files"], 3)
        self.assertEqual(report["origins"]["git_files"], 0)

    def test_contract_clock_window_does_not_admit_neighbor_or_nested_trees(self):
        prefix, pin = self.contract_clock_window()
        alternatives = (
            prefix.parent / "2026-10-24-clock-window",
            prefix / "nested",
            Path("codex-rs/hepta-contracts/src"),
        )
        for other in alternatives:
            with self.subTest(path=other):
                other_pin = other / "retained_tree.json"
                (self.repo / other).mkdir(parents=True, exist_ok=True)
                changed = dict(self.pin, path=other.as_posix())
                (self.repo / other_pin).write_text(json.dumps(changed) + "\n")
                self.assert_refused_before_output(self.cli(pin=other_pin))
        for unsafe in (
            str(prefix) + "/../2026-10-23-clock-window/retained_tree.json",
            str(prefix) + "//retained_tree.json",
            "/" + str(pin),
        ):
            with self.subTest(path=unsafe):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(self.repo / "scripts/restore_retained_tree.py"),
                        "--pin",
                        unsafe,
                        "--output",
                        str(self.output),
                    ],
                    env=self.environment,
                    capture_output=True,
                    check=False,
                )
                self.assert_refused_before_output(result)

    def test_contract_clock_window_damaged_alias_never_falls_back(self):
        prefix, pin = self.contract_clock_window()
        (self.repo / prefix / "a/inputs/one.json.gz").write_bytes(b"damaged")
        self.assert_refused_before_output(self.cli(pin=pin))


if __name__ == "__main__":
    unittest.main()
