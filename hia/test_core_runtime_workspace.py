"""Regression controls for Core's independent runtime source transport."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import types
import unittest

import core_runtime_workspace as W
import qualification_custody as C


class CoreRuntimeWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.output = self.root / "evidence"
        (self.output / "tmp").mkdir(parents=True)
        (self.output / "reports").mkdir()
        self.run = types.SimpleNamespace(output=self.output, summary={})
        self.runtime = self.output / "tmp" / "runtime"
        env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        def git(*args):
            subprocess.run(["git", "-c", "user.name=Workspace Transport Test",
                            "-c", "user.email=workspace-transport@example.invalid",
                            "-c", "core.hooksPath=" + os.devnull, "-C", str(self.repo), *args],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        git("init", "--quiet")
        (self.repo / "codex-rs/core").mkdir(parents=True)
        (self.repo / "codex-rs/core/input.txt").write_bytes(b"fixed fixture\n")
        (self.repo / "codex-rs/core/empty").mkdir()
        (self.repo / "codex-rs/core/relative-link").symlink_to("input.txt")
        executable = self.repo / "codex-rs/core/executable"
        executable.write_bytes(b"#!/bin/sh\nexit 0\n")
        executable.chmod(0o755)
        git("add", "--all")
        git("commit", "--quiet", "-m", "Bound fixture source")

    def copy_source(self):
        return W.copy_runtime_source(self.run, self.repo, self.runtime, "case")

    def inventory(self):
        return {"test-count": 1, "rust-build-meta": {"target-directory": "/owned/target"},
                "rust-suites": {"codex-core::all": {
                    "package-name": "codex-core", "binary-id": "codex-core::all",
                    "binary-path": "/owned/target/core-test", "cwd": str(self.repo / "codex-rs/core"),
                    "status": "listed", "testcases": {"fixture": {
                        "kind": "test", "ignored": False, "filter-match": {"status": "matches"}}}}}}

    def ready_state(self):
        state = self.copy_source()
        original = self.inventory()
        relocated = copy.deepcopy(original)
        relocated["rust-suites"]["codex-core::all"]["cwd"] = str(self.runtime / "codex-rs/core")
        for key, value in [("original_inventory", original), ("relocated_inventory", relocated),
                           ("cargo_metadata", {"workspace_root": str(self.repo / "codex-rs")}),
                           ("binaries_metadata", {"rust-build-meta": original["rust-build-meta"]})]:
            state[key] = W.retained_json(self.run, key + ".json", value)
        state["configuration"] = C.put(self.output / "configuration.toml", b"[profile.local]\nretries = 0\n")
        # A real independent ELF is used only as an immutable input fixture.
        # This test does not present it as a compiled Core consumer.
        target = self.root / "target"
        target.mkdir()
        original_elf = target / "fixture-elf"
        shutil.copyfile(shutil.which("true"), original_elf)
        original_elf.chmod(0o755)
        C.TARGET, C.OUT = target, self.output
        retained = C.preserve_elf(original_elf, self.output / "preserved/fixture-elf", True)
        state["preserved"] = {"all_non_test_binaries_retained": True,
                              "non_test_binary_count": 0, "non_test_binaries": [],
                              "executables": [retained]}
        state.update(ready=True, native=False)
        return state

    def test_runtime_directory_writes_leave_complete_authoritative_source_unchanged(self):
        state = self.copy_source()
        before = W.physical_snapshot(self.repo)
        runtime_before = W.physical_snapshot(self.runtime)
        generated = self.runtime / "codex-rs/core/temporary-test-output"
        generated.mkdir()
        (generated / "file").write_bytes(b"actual output")
        (generated / "file").unlink()
        generated.rmdir()
        self.assertEqual(W.physical_snapshot(self.repo), before)
        self.assertNotEqual(W.physical_snapshot(self.runtime), runtime_before)
        self.assertEqual(C.source_inventory(self.runtime), C.source_inventory(self.repo))
        self.assertEqual(state["tracked_files"], 3)

    def test_complete_source_copy_retains_symlinks_modes_empty_directories_and_git(self):
        self.copy_source()
        self.assertTrue((self.runtime / "codex-rs/core/empty").is_dir())
        self.assertTrue((self.runtime / "codex-rs/core/relative-link").is_symlink())
        self.assertEqual(os.readlink(self.runtime / "codex-rs/core/relative-link"), "input.txt")
        self.assertEqual((self.runtime / "codex-rs/core/executable").stat().st_mode & 0o777, 0o755)
        self.assertTrue((self.runtime / ".git/objects").is_dir())
        self.assertEqual(W.logical_snapshot(W.physical_snapshot(self.repo)),
                         W.logical_snapshot(W.physical_snapshot(self.runtime)))

    def test_runtime_destination_must_be_outside_source(self):
        with self.assertRaisesRegex(ValueError, "independent runtime source"):
            W.copy_runtime_source(self.run, self.repo, self.repo / "child", "case")

    def test_inventory_accepts_only_working_directory_remap(self):
        original = self.inventory()
        relocated = copy.deepcopy(original)
        relocated["rust-suites"]["codex-core::all"]["cwd"] = str(self.runtime / "codex-rs/core")
        result = W.compare_inventory(original, relocated, self.repo, self.runtime)
        self.assertTrue(result["all_inventory_fields_equal_except_cwd"])
        for key, value in [("binary-path", "/different/executable"), ("status", "skipped"),
                           ("cwd", str(self.repo / "codex-rs/core"))]:
            with self.subTest(field=key):
                changed = copy.deepcopy(relocated)
                changed["rust-suites"]["codex-core::all"][key] = value
                with self.assertRaisesRegex(ValueError, "changed more than"):
                    W.compare_inventory(original, changed, self.repo, self.runtime)
        changed = copy.deepcopy(relocated)
        changed["rust-suites"]["codex-core::all"]["testcases"].clear()
        with self.assertRaisesRegex(ValueError, "changed more than"):
            W.compare_inventory(original, changed, self.repo, self.runtime)

    def test_execution_command_binds_native_features_and_keeps_runtime_policy(self):
        state = {"ready": True, "native": True, "runtime": str(self.runtime),
                 "configuration": {"path": "/fixed/nextest.toml"},
                 "cargo_metadata": {"path": "/fixed/cargo.json"},
                 "binaries_metadata": {"path": "/fixed/binaries.json"}}
        policy = ["--config-file", "/fixed/nextest.toml", "--profile", "local", "--ignore-default-filter",
                  "--no-tests", "fail", "--retries", "0", "--run-ignored", "all"]
        original = ["just", "test", "-p", "codex-core", "--locked", *policy,
                    "--features", "codex-core/hia-native", "--test-threads", "2"]
        expected = ["just", "test", *W.reuse_arguments(state), *policy, "--test-threads", "2"]
        self.assertEqual(W.execution_command(original, state), expected)
        retry = original.index("--retries") + 1
        changed = list(original)
        changed[retry] = "1"
        with self.assertRaisesRegex(ValueError, "execution policy changed"):
            W.execution_command(changed, state)
        changed = list(original)
        changed[changed.index("codex-core/hia-native")] = "other-feature"
        with self.assertRaisesRegex(ValueError, "native Core features changed"):
            W.execution_command(changed, state)

    def test_complete_recheck_preserves_real_elf_and_rejects_fixture_drift(self):
        state = self.ready_state()
        self.assertTrue(W.recheck(state)["authoritative_source_P9_unchanged"])
        (self.runtime / "codex-rs/core/input.txt").write_bytes(b"changed fixture\n")
        with self.assertRaisesRegex(ValueError, "source must remain clean"):
            W.recheck(state)

    def test_original_empty_directory_mutation_is_detected_after_cleanup(self):
        state = self.ready_state()
        empty = self.repo / "codex-rs/core/transient"
        empty.mkdir()
        empty.rmdir()
        with self.assertRaisesRegex(ValueError, "physical identity changed"):
            W.recheck(state)

    def test_inventory_evidence_mutation_is_detected(self):
        state = self.ready_state()
        Path(state["relocated_inventory"]["path"]).write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "runtime evidence changed"):
            W.recheck(state)

    def replay_fixture(self):
        state = self.ready_state()
        label = "default-codex-core"
        relocated = Path(state["relocated_inventory"]["path"]).read_bytes()
        state["relocated_inventory"] = C.put(
            self.output / "logs" / (label + "-runtime-compiled-custody.stdout"), relocated)
        state["cargo_metadata"] = W.retained_json(self.run, "replay-cargo.json", {
            "workspace_root": str(self.repo / "codex-rs"), "target_directory": "/owned/target"})
        state["preserved"]["inventory"] = state["original_inventory"]
        common = ["--config-file", state["configuration"]["path"], "--profile", "local",
                  "--ignore-default-filter", "--run-ignored", "all"]
        workspace = {"source": str(self.repo), "path": str(self.runtime), "native": False,
                     "evidence": {key: state[key] for key in W.EVIDENCE_KEYS},
                     "metadata_commands": {
                         "binaries": ["cargo", "nextest", "list", "--locked", "-p", W.PACKAGE,
                                      *common, "--message-format", "json", "--list-type", "binaries-only"],
                         "cargo": ["cargo", "metadata", "--locked", "--format-version", "1"]}}
        current = {"status": "passed", "name": label + "-runtime-compiled-custody",
                   "command": ["cargo", "nextest", "list", *W.reuse_arguments(state), *common,
                               "--message-format", "json"],
                   "result": {"inventory": state["relocated_inventory"],
                              "configuration": state["configuration"], "preserved": state["preserved"],
                              "compiled_test_ids": [["codex-core::all", "fixture"]],
                              "runtime_workspace": workspace}}
        post = {"status": "passed", "result": W.recheck(
            state, run=self.run, label=label, completed=True)}
        return label, current, post

    def test_offline_replay_reads_complete_physical_and_runtime_fixture_evidence(self):
        label, current, post = self.replay_fixture()
        self.assertTrue(W.replay_runtime(self.output, label, current, post)["runtime_workspace_replayed"])
        source_after = Path(post["result"]["source_after"]["path"])
        original = source_after.read_bytes()
        changed = json.loads(original)
        changed[0]["identity"][7] += 1
        source_after.write_text(json.dumps(changed))
        post["result"]["source_after"] = C.identity(source_after)
        with self.assertRaisesRegex(ValueError, "full source physical snapshot changed"):
            W.replay_runtime(self.output, label, current, post)
        source_after.write_bytes(original)
        post["result"]["source_after"] = C.identity(source_after)
        runtime_after = Path(post["result"]["runtime_source_after"]["path"])
        changed = json.loads(runtime_after.read_bytes())
        changed["commit"] = "0" * 40
        runtime_after.write_text(json.dumps(changed))
        post["result"]["runtime_source_after"] = C.identity(runtime_after)
        with self.assertRaisesRegex(ValueError, "runtime tracked fixtures or Git identity changed"):
            W.replay_runtime(self.output, label, current, post)

    def test_offline_replay_rejects_inventory_and_feature_changes(self):
        label, current, post = self.replay_fixture()
        changed = copy.deepcopy(current)
        changed["result"]["compiled_test_ids"].clear()
        with self.assertRaisesRegex(ValueError, "complete original custody binding"):
            W.replay_runtime(self.output, label, changed, post)
        changed = copy.deepcopy(current)
        changed["result"]["runtime_workspace"]["metadata_commands"]["cargo"].extend(["--all-features"])
        with self.assertRaisesRegex(ValueError, "commands or native features changed"):
            W.replay_runtime(self.output, label, changed, post)


if __name__ == "__main__":
    unittest.main()
