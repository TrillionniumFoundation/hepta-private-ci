"""Harness tests only: fixture files are never claimed as compiled Rust."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
from ndu_fixed_support import copy_frozen, record, execute
from ndu_fixed_cases import cases
from ndu_fixed_dependencies import freeze
from test_ndu_fixed_abi import admit_contract, decode_answers
import ndu_fixed_oracle as oracle


class GraphFixture:
    """Synthetic Cargo metadata exercises selection. No compiler is invoked."""
    def __init__(self, root):
        self.root, self.source, self.target = root, root / "source", root / "target"
        self.messages, self.metadata = root / "cargo.jsonl", root / "metadata.json"
        self.packages, self.nodes, self.rows, self.fingerprints = [], [], [], {}
        self.add_unit("codex_hepta_types", "1111111111111111", 19)
        self.add_unit("codex_hepta_ndu", "2222222222222222", 29)
        parent, child = self.packages[1], self.packages[0]
        parent["dependencies"] = [{"kind": None, "name": child["name"], "rename": "fixed_alias",
                                   "path": str(Path(child["manifest_path"]).parent)}]
        self.nodes[1]["deps"] = [{"name": "fixed_alias", "pkg": child["id"],
                                 "dep_kinds": [{"kind": None, "target": None}]}]
        self.fingerprints["2222222222222222"]["deps"] = [[0, "fixed_alias", False, 19]]

    def add_unit(self, name, suffix, marker):
        package_name = name.replace("_", "-")
        crate = self.source / "codex-rs" / name.removeprefix("codex_").replace("_", "-")
        crate.mkdir(parents=True, exist_ok=True)
        (crate / "src").mkdir(exist_ok=True)
        (crate / "src/lib.rs").write_text("// Synthetic harness fixture, not a real library.\n")
        (crate / "Cargo.toml").write_text(f'[package]\nname="{package_name}"\nversion="0.0.0"\n')
        identity = "path+file://" + str(crate) + "#" + package_name + "@0.0.0"
        target = {"name": name, "kind": ["lib"], "crate_types": ["lib"],
                  "src_path": str(crate / "src/lib.rs"), "edition": "2024"}
        paths = []
        for extension in ("rlib", "rmeta"):
            path = self.target / "debug/deps" / ("lib" + name + "-" + suffix + "." + extension)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"NOT A RUST ARTIFACT: guard fixture\n" + suffix.encode())
            paths.append(str(path))
        self.rows.append({"reason": "compiler-artifact", "package_id": identity,
                          "manifest_path": str(crate / "Cargo.toml"), "target": target,
                          "features": ["default"] if name == "codex_hepta_types" else [], "filenames": paths, "fresh": False,
                          "profile": {"debug_assertions": True, "debuginfo": 1,
                                      "opt_level": "0", "overflow_checks": True, "test": False}})
        if not any(row["id"] == identity for row in self.packages):
            self.packages.append({"id": identity, "name": package_name, "version": "0.0.0", "source": None,
                                  "manifest_path": str(crate / "Cargo.toml"), "targets": [target], "dependencies": []})
            self.nodes.append({"id": identity, "deps": []})
        fingerprint = self.target / "debug/.fingerprint" / (package_name + "-" + suffix) / ("lib-" + name)
        fingerprint.parent.mkdir(parents=True, exist_ok=True)
        fingerprint.write_text(marker.to_bytes(8, "little").hex())
        self.fingerprints[suffix] = {"rustc": 12345, "compile_kind": 0, "features": json.dumps(["default"] if name == "codex_hepta_types" else []), "deps": []}
        self.fingerprints[suffix]["_path"] = str(fingerprint.with_suffix(".json"))

    def write(self, terminal=None):
        for data in self.fingerprints.values():
            Path(data["_path"]).write_text(json.dumps({k: v for k, v in data.items() if k != "_path"}))
        tail = {"reason": "build-finished", "success": True} if terminal is None else terminal
        self.messages.write_text("".join(json.dumps(row) + "\n" for row in [*self.rows, tail]))
        self.metadata.write_text(json.dumps({"version": 1, "workspace_root": str(self.source / "codex-rs"),
                                             "target_directory": str(self.target), "packages": self.packages,
                                             "resolve": {"nodes": self.nodes}}))

    def run(self):
        return freeze(self.messages, self.metadata, self.source, self.target, self.root / "frozen")


class PreparationTests(unittest.TestCase):
    def graph(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return GraphFixture(Path(temporary.name))

    def test_renamed_alias_selects_original_types_by_package_and_marker(self):
        fixture = self.graph()
        fixture.write()
        report = fixture.run()
        self.assertEqual(set(report["roots"]), {"codex_hepta_ndu", "codex_hepta_types"})
        self.assertEqual(report["edges"][0]["alias"], "fixed_alias")
        self.assertTrue(all(row["independent_inode"] for row in report["files"]))

    def test_missing_root_is_rejected(self):
        fixture = self.graph()
        fixture.rows = fixture.rows[:1]
        fixture.write()
        with self.assertRaisesRegex(ValueError, "missing original"):
            fixture.run()

    def test_wrong_marker_cannot_select_a_nearby_types_library(self):
        fixture = self.graph()
        fixture.fingerprints["2222222222222222"]["deps"][0][3] = 20
        fixture.write()
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            fixture.run()

    def test_ambiguous_equal_marker_is_rejected(self):
        fixture = self.graph()
        fixture.add_unit("codex_hepta_types", "3333333333333333", 19)
        fixture.write()
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            fixture.run()

    def test_unresolved_dependency_alias_is_rejected(self):
        fixture = self.graph()
        fixture.nodes[1]["deps"] = []
        fixture.write()
        with self.assertRaisesRegex(ValueError, "resolved declaration"):
            fixture.run()

    def test_changed_root_profile_is_rejected(self):
        fixture = self.graph()
        fixture.rows[1]["profile"]["opt_level"] = "3"
        fixture.write()
        with self.assertRaisesRegex(ValueError, "profile differs"):
            fixture.run()

    def test_fingerprint_features_must_match_emitted_unit(self):
        fixture = self.graph()
        fixture.fingerprints["1111111111111111"]["features"] = '["hia-native"]'
        fixture.write()
        with self.assertRaisesRegex(ValueError, "features differ"):
            fixture.run()

    def test_failed_or_incomplete_cargo_record_is_rejected(self):
        for tail in ({"reason": "build-finished", "success": False}, {"reason": "compiler-message"}):
            with self.subTest(tail=tail):
                fixture = self.graph()
                fixture.write(tail)
                with self.assertRaisesRegex(ValueError, "successful terminal"):
                    fixture.run()

    def test_independent_copy_and_symlink_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "input").write_bytes(b"original")
            result = copy_frozen(root / "input", root / "copy")
            self.assertNotEqual(result["source_identity"]["inode"], result["frozen_identity"]["inode"])
            (root / "alias").symlink_to(root / "input")
            with self.assertRaisesRegex(ValueError, "symlink"):
                record(root / "alias")

    def test_original_corpus_plus_exact_eight_without_fraction_answers(self):
        rows = cases()
        raw = b"".join(struct.pack("<qq", *pair) for pair in rows)
        self.assertEqual(len(rows), 17697)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "f42d04560616bc1acd5862785c55bd8400d9b7bbd6fd15b0c3c2e919bf614c76")
        with self.assertRaisesRegex(ValueError, "answer stream is incomplete"):
            decode_answers(bytes(24), len(rows))

    def test_nonzero_child_preserves_both_original_streams(self):
        with tempfile.TemporaryDirectory() as directory:
            report = {"commands": []}
            root = Path(directory)
            command = [sys.executable, "-B", "-c", "import sys;print('out');print('err',file=sys.stderr);sys.exit(7)"]
            with self.assertRaisesRegex(ValueError, "actual command failed"):
                execute("failure", command, root, report, dict(os.environ))
            retained = json.loads((root / "failure.command.json").read_bytes())
            self.assertEqual(retained["returncode"], 7)
            self.assertEqual((root / "failure.stdout").read_bytes(), b"out\n")
            self.assertEqual((root / "failure.stderr").read_bytes(), b"err\n")
            self.assertFalse(retained["passed"])

    def test_timeout_preserves_actual_failure_and_kills_own_group(self):
        with tempfile.TemporaryDirectory() as directory:
            report = {"commands": []}
            root = Path(directory)
            command = [sys.executable, "-B", "-c", "import time;print('started',flush=True);time.sleep(30)"]
            with self.assertRaisesRegex(ValueError, "actual command failed"):
                execute("timeout", command, root, report, dict(os.environ), timeout=0.2)
            retained = json.loads((root / "timeout.command.json").read_bytes())
            self.assertTrue(retained["timed_out"])
            self.assertTrue(retained["process_group_signals"])
            self.assertFalse(retained["passed"])
            self.assertEqual((root / "timeout.stdout").read_bytes(), b"started\n")

    def test_cleanup_error_cannot_suppress_original_streams_or_turn_green(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = {"commands": []}
            with patch("ndu_fixed_support.os.killpg", side_effect=PermissionError("injected cleanup failure")):
                with self.assertRaisesRegex(ValueError, "actual command failed"):
                    execute("cleanup", [sys.executable, "-B", "-c", "print('completed')"],
                            root, report, dict(os.environ))
            retained = json.loads((root / "cleanup.command.json").read_bytes())
            self.assertEqual(retained["returncode"], 0)
            self.assertEqual((root / "cleanup.stdout").read_bytes(), b"completed\n")
            self.assertTrue(retained["cleanup_errors"])
            self.assertFalse(retained["passed"])


class OriginalWorkspaceTests(unittest.TestCase):
    """Use small real Git repositories only to exercise fail-closed source checks."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="ndu-original-workspace-test-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.source = self.base / "original"
        self.current = self.base / "current"
        self.current.mkdir()
        (self.source / "codex-rs/hepta-ndu/src").mkdir(parents=True)
        self.owner = self.source / "codex-rs/hepta-ndu/src/fixed.rs"
        self.owner.write_text("// Git identity control fixture; never compiled as Rust.\n")
        (self.source / ".gitignore").write_text("ignored.tmp\n")
        lock = self.source / "codex-rs/Cargo.lock"
        lock.write_text("version = 4\n")
        toolchain = self.source / "codex-rs/rust-toolchain.toml"
        toolchain.write_text('[toolchain]\nchannel = "1.96.0"\n')
        for argv in (["init", "-q"], ["add", "."], ["-c", "user.name=Fixture",
                     "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                     "commit", "-qm", "original source fixture"]):
            subprocess.run(["git", "-C", str(self.source), *argv], check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.original = {
            "ROOT": self.current,
            "REVISION": oracle.git(self.source, "rev-parse", "HEAD").decode().strip(),
            "TREE": oracle.git(self.source, "rev-parse", "HEAD^{tree}").decode().strip(),
            "LOCK_SHA": record(lock)["sha256"], "TOOLCHAIN_SHA": record(toolchain)["sha256"],
        }
        for name, value in self.original.items():
            patched = patch.object(oracle, name, value)
            patched.start()
            self.addCleanup(patched.stop)

    def test_complete_original_tree_remains_independent_of_current_lock(self):
        before = oracle.workspace_state(self.source)
        (self.current / "codex-rs").mkdir()
        (self.current / "codex-rs/Cargo.lock").write_text("different current dependency graph\n")
        self.assertEqual(oracle.workspace_state(self.source), before)
        self.assertEqual((before["files"], before["revision"], before["tree"]),
                         (4, self.original["REVISION"], self.original["TREE"]))

    def test_assume_unchanged_cannot_hide_modified_original_bytes(self):
        oracle.git(self.source, "update-index", "--assume-unchanged", "codex-rs/hepta-ndu/src/fixed.rs")
        self.owner.write_text("// Changed source hidden from the ordinary index check.\n")
        with self.assertRaisesRegex(ValueError, "actual original source bytes differ"):
            oracle.workspace_state(self.source)

    def test_untracked_and_ignored_original_inputs_are_rejected(self):
        for name in ("untracked.tmp", "ignored.tmp"):
            with self.subTest(name=name):
                path = self.source / name
                path.write_text("unexpected input")
                try:
                    with self.assertRaisesRegex(ValueError, "not completely clean"):
                        oracle.workspace_state(self.source)
                finally:
                    path.unlink()

    def test_wrong_revision_and_tracked_mode_are_rejected(self):
        with patch.object(oracle, "REVISION", "a" * 40):
            with self.assertRaisesRegex(ValueError, "revision/tree differs"):
                oracle.workspace_state(self.source)
        self.owner.chmod(0o755)
        with self.assertRaises(ValueError):
            oracle.workspace_state(self.source)

    def test_original_workspace_cannot_be_current_checkout(self):
        with patch.object(oracle, "ROOT", self.source):
            with self.assertRaisesRegex(ValueError, "separate from the current checkout"):
                oracle.workspace_state(self.source)


class TargetAndEnvironmentTests(unittest.TestCase):
    def test_answer_decoder_rejects_malformed_actual_oracle_streams(self):
        success = struct.pack("<3Q", 1, 0, 1 << 63)
        overflow = struct.pack("<3Q", 1, 1, 0)
        self.assertEqual(decode_answers(success + overflow, 2), [success, overflow])
        for words in ((2, 0, 0), (1, 2, 0), (1, 1, 7)):
            with self.subTest(words=words):
                with self.assertRaisesRegex(ValueError, "malformed arithmetic result"):
                    decode_answers(success + struct.pack("<3Q", *words), 2)

    def test_actual_registered_contract_is_required_before_original_build(self):
        hia = Path(__file__).resolve().parents[1]
        report = {"inputs": {}}
        admit_contract(hia, report)
        self.assertEqual(report["buffer_contract"]["input"]["bytes"], 32)
        self.assertEqual(report["buffer_contract"]["output"]["bytes"], 24)
        with tempfile.TemporaryDirectory() as directory:
            copied = Path(directory)
            (copied / "ndu_fixed.hepta").write_bytes((hia / "ndu_fixed.hepta").read_bytes())
            contract = json.loads((hia / "ndu_fixed.buffer_contract.json").read_bytes())
            contract["abi"]["invalid_before_short"] = False
            (copied / "ndu_fixed.buffer_contract.json").write_text(json.dumps(contract))
            with self.assertRaisesRegex(ValueError, "ABI guarantees differ"):
                admit_contract(copied, {"inputs": {}})

    def test_foreign_nonempty_target_is_rejected_without_a_lock_write(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            original = target / "another-owner"
            original.write_bytes(b"retain all existing bytes")
            before = record(original)
            with self.assertRaisesRegex(ValueError, "another task's nonempty target"):
                oracle.acquire_target(target, {"identity": "fixture"})
            self.assertEqual({path.name for path in target.iterdir()}, {"another-owner"})
            self.assertEqual(record(original), before)

    def test_same_owner_target_is_exclusive_and_identity_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            identity = {"identity": "fixture"}
            lease, proof = oracle.acquire_target(target, identity)
            try:
                with self.assertRaises(BlockingIOError):
                    oracle.acquire_target(target, identity)
                with self.assertRaisesRegex(ValueError, "another source/toolchain"):
                    oracle.acquire_target(target, {"identity": "different"})
            finally:
                lease.close()
            next_lease, after = oracle.acquire_target(target, identity)
            next_lease.close()
            self.assertEqual(proof, after)

    def test_tool_overrides_are_removed_before_any_workspace_or_cargo_command(self):
        names = ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                 "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                 "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTFLAGS", "CARGO_BUILD_TARGET",
                 "CARGO_BUILD_TARGET_DIR", "CARGO_BUILD_INCREMENTAL", "CARGO_INCREMENTAL",
                 "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS",
                 "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER",
                 "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER", "GIT_DIR", "GIT_WORK_TREE")
        captured = {}
        def stop_before_commands(work, explicit, report, environment):
            captured.update(environment)
            raise RuntimeError("stop before any original command")
        environment = {name: "untrusted-control-fixture" for name in names}
        environment.update(CARGO_NET_OFFLINE="true", CODEX_SANDBOX="unchanged-fixture")
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, environment, clear=True), \
                patch.object(oracle, "prepare_workspace", stop_before_commands):
            report = {}
            with self.assertRaisesRegex(RuntimeError, "stop before any original command"):
                oracle.build_original(Path(directory), None, report)
        self.assertFalse(set(names) & set(captured))
        self.assertEqual(captured["CARGO_NET_OFFLINE"], "true")
        self.assertEqual(captured["CODEX_SANDBOX"], "unchanged-fixture")
        self.assertEqual(report["commands"], [])

    def test_profile_override_is_rejected_before_any_command(self):
        with patch.dict(os.environ, {"CARGO_PROFILE_DEV_OPT_LEVEL": "3"}, clear=True):
            report = {}
            with self.assertRaisesRegex(ValueError, "profiles cannot be overridden"):
                oracle.build_original(Path("unused-fixture"), None, report)
            self.assertEqual(report["commands"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
