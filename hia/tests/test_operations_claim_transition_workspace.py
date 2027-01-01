"""Exercise historical workspace admission with real isolated Git worktrees."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import operations_claim_transition_oracle as oracle


class OriginalWorkspaceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-claim-history-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.current = self.directory / "current"
        self.current.mkdir()
        self.work = self.directory / "observations"
        self.work.mkdir()
        self.original_lock = b"original locked graph\n"
        self.current_lock = b"current graph with a new test dependency\n"
        (self.current / "codex-rs").mkdir()
        (self.current / "codex-rs/Cargo.lock").write_bytes(self.original_lock)
        (self.current / "codex-rs/Cargo.toml").write_text("[workspace]\n")
        (self.current / ".gitignore").write_text("*.local\n")
        files = {}
        for index in range(114):
            owner = "hepta-types" if index < 57 else "hepta-contracts"
            name = f"codex-rs/{owner}/src/source_{index}.rs"
            raw = f"// original dependency {index}\n".encode()
            path = self.current / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            files[name] = dict(bytes=len(raw), sha256=oracle.digest(raw),
                               git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())
        self.git("init", "-q")
        self.git("add", ".")
        self.commit("original")
        self.revision = self.git("rev-parse", "HEAD").decode().strip()
        self.tree = self.git("rev-parse", "HEAD^{tree}").decode().strip()
        (self.current / "codex-rs/Cargo.lock").write_bytes(self.current_lock)
        self.git("add", "codex-rs/Cargo.lock")
        self.commit("current dependency change")
        manifest = dict(schema="codex.hia.operations-claim-original-dependencies.v1",
                        revision=self.revision, workspace_lock_sha256=oracle.digest(self.original_lock),
                        files=files)
        raw = json.dumps(manifest).encode()
        path = self.current / "hia/tests/fixtures/dependencies.json"
        path.parent.mkdir(parents=True)
        path.write_bytes(raw)
        self.contract = {"original_dependency_manifest": {
            "path": str(path.relative_to(self.current)), "bytes": len(raw), "sha256": oracle.digest(raw)}}
        self.patcher = patch.multiple(oracle, ROOT=self.current, REVISION=self.revision, TREE=self.tree,
                                      LOCK_SHA=oracle.digest(self.original_lock),
                                      DEPENDENCY_MANIFEST_SHA=oracle.digest(raw))
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.report = {}

    def git(self, *arguments, root=None):
        return subprocess.check_output(["git", "-C", str(root or self.current), *arguments],
                                       stderr=subprocess.PIPE)

    def commit(self, message):
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", message)

    def prepare(self):
        return oracle.prepare_original_workspace(self.work, None, self.report)

    def test_actual_worktree_keeps_old_lock_when_current_lock_changes(self):
        original = self.prepare()
        manifest, inputs = oracle.dependency_inputs(self.contract, original)
        self.assertEqual((original / "codex-rs/Cargo.lock").read_bytes(), self.original_lock)
        self.assertEqual((self.current / "codex-rs/Cargo.lock").read_bytes(), self.current_lock)
        self.assertEqual(manifest["workspace_lock_sha256"], oracle.digest(self.original_lock))
        self.assertIn(str(original / "codex-rs/Cargo.lock"), inputs)
        self.assertNotIn(str(self.current / "codex-rs/Cargo.lock"), inputs)
        self.assertEqual(oracle.original_workspace_state(original), self.report["original_workspace"])

    def test_explicit_original_reuses_exact_tree_without_a_second_worktree(self):
        original = self.prepare()
        next_work = self.directory / "next-observations"
        next_work.mkdir()
        report = {}
        selected = oracle.prepare_original_workspace(next_work, original, report)
        self.assertEqual(selected, original)
        self.assertEqual(report, {"original_workspace": self.report["original_workspace"]})
        self.assertFalse((next_work / "original-workspace").exists())

    def test_current_lock_cannot_be_substituted_for_original_lock(self):
        original = self.prepare()
        (original / "codex-rs/Cargo.lock").write_bytes(self.current_lock)
        with self.assertRaisesRegex(AssertionError, "original locked dependency graph changed"):
            oracle.dependency_inputs(self.contract, original)

    def test_missing_history_fails_without_creating_or_falling_back(self):
        with patch.object(oracle, "REVISION", "f" * 40):
            with self.assertRaisesRegex(AssertionError, "missing original Git tree"):
                self.prepare()
        self.assertFalse((self.work / "original-workspace").exists())

    def test_existing_output_and_evidence_are_preserved(self):
        original = self.prepare()
        marker = original / "prior-evidence.local"
        marker.write_text("preserve the first attempt")
        with self.assertRaisesRegex(AssertionError, "preserve the previous original workspace"):
            self.prepare()
        self.assertEqual(marker.read_text(), "preserve the first attempt")

    def test_current_checkout_and_wrong_revision_are_rejected(self):
        with self.assertRaisesRegex(AssertionError, "independent"):
            oracle.original_workspace_state(self.current)
        wrong = self.directory / "wrong-revision"
        self.git("worktree", "add", "--detach", str(wrong), "HEAD")
        with self.assertRaisesRegex(AssertionError, "revision or tree differs"):
            oracle.original_workspace_state(wrong)

    def test_ignored_file_cannot_change_original_build_configuration(self):
        original = self.prepare()
        (original / "injected.local").write_text("untracked input")
        with self.assertRaisesRegex(AssertionError, "including ignored files"):
            oracle.original_workspace_state(original)

    def test_byte_verification_catches_assume_unchanged_manifest(self):
        original = self.prepare()
        path = original / "codex-rs/Cargo.toml"
        before = path.stat()
        self.git("update-index", "--assume-unchanged", "codex-rs/Cargo.toml", root=original)
        path.write_text("[workspacE]\n")
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(self.git("status", "--porcelain=v1", root=original), b"")
        with self.assertRaisesRegex(AssertionError, "workspace bytes differ: codex-rs/Cargo.toml"):
            oracle.original_workspace_state(original)

    def test_original_dependency_changes_fail_even_with_an_unchanged_lock(self):
        original = self.prepare()
        source = original / "codex-rs/hepta-types/src/source_0.rs"
        source.write_text("// a different dependency\n")
        with self.assertRaisesRegex(AssertionError, "original dependency source changed"):
            oracle.dependency_inputs(self.contract, original)


if __name__ == "__main__":
    unittest.main()
