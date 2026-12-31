"""Focused custody controls. Synthetic ELF metadata is never executed."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qualification_custody as C


class CustodyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.out, self.target = self.root / "out", self.root / "target"
        self.out.mkdir()
        self.target.mkdir()
        self.run = SimpleNamespace(output=self.out, summary={
            "cargo_targets": {"default": str(self.target), "native": str(self.root / "native")}})

    def tearDown(self):
        self.tmp.cleanup()

    def retained_fixture(self):
        paths = [self.target / name for name in ("tests", "helper")]
        for path in paths:
            path.write_bytes(b"\x7fELFmetadata-fixture-not-executed")
            path.chmod(0o755)
        data = {"test-count": 1, "rust-suites": {"fixture": {
            "binary-id": "fixture", "package-name": "fixture", "status": "listed",
            "binary-path": str(paths[0]), "testcases": {"works": {
                "kind": "test", "filter-match": {"status": "matches"}, "ignored": False}}}},
            "rust-build-meta": {"target-directory": str(self.target),
                "non-test-binaries": {"fixture-id": [{"name": "helper", "kind": "bin", "path": "helper"}]}}}
        inventory = self.out / "inventory.json"
        inventory.write_text(json.dumps(data))
        bundle = C.capture(self.run, inventory, "fixture", "default-fixture")
        return bundle, paths

    def test_independent_test_and_helper_copies_detect_both_kinds_of_drift(self):
        bundle, paths = self.retained_fixture()
        self.assertEqual(bundle["non_test_binary_count"], 1)
        retained = Path(bundle["executables"][0]["preserved"]["path"])
        self.assertNotEqual(paths[0].stat().st_ino, retained.stat().st_ino)
        C.verify_preserved(bundle, True)
        paths[1].write_bytes(b"changed helper")
        with self.assertRaises(ValueError):
            C.verify_preserved(bundle, True)
        C.verify_preserved(bundle, False)
        retained.write_bytes(b"changed retained copy")
        with self.assertRaises(ValueError):
            C.verify_preserved(bundle, False)

    def test_release_requires_posthash_and_keeps_independent_bytes_and_helpers(self):
        bundle, paths = self.retained_fixture()
        with self.assertRaisesRegex(ValueError, "post-execution"):
            C.release_test_binaries(self.run, bundle, self.target, None, {})
        self.assertTrue(all(path.exists() for path in paths))
        posthash = C.verify_preserved(bundle, True)
        original = C.identity(paths[0])
        stage = {}
        released = C.release_test_binaries(self.run, bundle, self.target, posthash, stage)
        self.assertIs(released, stage["test_cache_release"])
        self.assertEqual(len(released["released"]), 1)
        self.assertEqual(released["unlinked_logical_bytes"], original["bytes"])
        self.assertFalse(paths[0].exists())
        self.assertTrue(paths[1].exists())
        C.verify_preserved(bundle, False)
        paths[0].write_bytes(b"replacement current Cargo output")
        C.verify_preserved(bundle, False)
        with self.assertRaises(ValueError):
            C.verify_preserved(bundle, True)

    def test_release_rejects_current_preserved_and_helper_drift_before_unlink(self):
        bundle, paths = self.retained_fixture()
        posthash = C.verify_preserved(bundle, True)
        retained = Path(bundle["executables"][0]["preserved"]["path"])
        for changed in (*paths, retained):
            with self.subTest(path=changed):
                original = changed.read_bytes()
                changed.write_bytes(b"changed before cache release")
                with self.assertRaises(ValueError):
                    C.release_test_binaries(self.run, bundle, self.target, posthash, {})
                self.assertTrue(all(path.exists() for path in paths))
                changed.write_bytes(original)

    def test_release_preserves_bound_runtime_paths_and_shared_inodes(self):
        bundle, paths = self.retained_fixture()
        posthash = C.verify_preserved(bundle, True)
        self.run.summary["external_artifact_hashes"] = {str(paths[0]): C.sha(paths[0])}
        kept = C.release_test_binaries(self.run, bundle, self.target, posthash, {})
        self.assertEqual(kept["released"], [])
        self.assertEqual(kept["kept"][0]["reason"], "bound runtime artifact")
        self.run.summary["external_artifact_hashes"].clear()
        alias = self.target / "runtime-alias"
        os.link(paths[0], alias)
        kept = C.release_test_binaries(self.run, bundle, self.target, posthash, {})
        self.assertEqual(kept["released"], [])
        self.assertEqual(kept["kept"][0]["reason"], "shared inode")
        self.assertTrue(all(path.exists() for path in (*paths, alias)))
        C.verify_preserved(bundle, True)

    def test_release_rejects_an_original_path_outside_the_owned_target(self):
        bundle, paths = self.retained_fixture()
        posthash = C.verify_preserved(bundle, True)
        outside = self.root / "outside-test"
        outside.write_bytes(paths[0].read_bytes())
        outside.chmod(paths[0].stat().st_mode & 0o7777)
        bundle["executables"][0]["original"] = C.identity(outside)
        with self.assertRaisesRegex(ValueError, "owned target"):
            C.release_test_binaries(self.run, bundle, self.target, posthash, {})
        self.assertTrue(all(path.exists() for path in (*paths, outside)))

    def test_exact_junit_rejects_duplicates_failures_and_retry_evidence(self):
        path = self.out / "junit.xml"
        good = '<testcase classname="fixture" name="works"/>'
        def write(body, count=1):
            path.write_text('<testsuites><testsuite tests="' + str(count) +
                '" failures="0" errors="0" skipped="0">' + body + '</testsuite></testsuites>')
        write(good)
        C.exact_junit(path, [["fixture", "works"]])
        for body, count in ((good + good, 2),
                            ('<testcase classname="fixture" name="missing"/>', 1),
                            ('<testcase classname="fixture" name="works"><failure/></testcase>', 1),
                            ('<testcase classname="fixture" name="works"><rerunFailure/></testcase>', 1)):
            write(body, count)
            with self.assertRaises(ValueError):
                C.exact_junit(path, [["fixture", "works"]])

    def test_git_source_archive_roundtrips_modes_and_symlinks_and_rejects_drift(self):
        repo = self.root / "source"
        repo.mkdir()
        def git(*args):
            subprocess.run(["git", "-C", str(repo), *args], check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        git("init")
        git("config", "user.name", "Qualification fixture")
        git("config", "user.email", "qualification@example.invalid")
        (repo / "source.txt").write_bytes(b"exact source\n")
        (repo / "run").write_bytes(b"#!/bin/sh\nexit 0\n")
        (repo / "run").chmod(0o755)
        (repo / "link").symlink_to("source.txt")
        git("add", ".")
        git("commit", "-m", "isolated source fixture")
        result = C.archive_source(self.run, repo)
        self.assertTrue(result["all_members_read_back"])
        stage = {"status": "passed", "result": result}
        C.finish(self.run, repo, stage, None)
        (repo / "source.txt").write_bytes(b"changed source\n")
        with self.assertRaises(ValueError):
            C.finish(self.run, repo, stage, None)

    def test_public_cli_unconditionally_enables_complete_gate(self):
        tree = ast.parse((Path(__file__).resolve().parents[1] / "validate.py").read_text())
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        calls = [n for n in ast.walk(main) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id == "validate"]
        self.assertEqual(len(calls), 1)
        value = {arg.arg: arg.value for arg in calls[0].keywords}["complete_consumers"]
        self.assertIsInstance(value, ast.Constant)
        self.assertIs(value.value, True)


if __name__ == "__main__":
    unittest.main()
