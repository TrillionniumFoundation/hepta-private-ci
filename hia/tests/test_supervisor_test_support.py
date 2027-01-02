"""Verify current helper artifacts and real local socket prerequisites without Cargo."""

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import test_validate as fixture
import supervisor_fixture_policy as policy
import supervisor_test_support as support


class SupervisorSupportTests(unittest.TestCase):
    def setUp(self):
        # Keep this unit fixture beside the inherited private validation root:
        # nesting another random directory exceeds the real CI socket geometry.
        # Only the test-owned root moves; the production probe stays unchanged.
        configured_root = os.environ.get("HIA_VALIDATION_TMP_ROOT")
        filesystem = Path(configured_root or "/tmp").resolve(strict=True)
        parent = filesystem.parent if configured_root else filesystem
        temporary = tempfile.TemporaryDirectory(prefix="", dir=parent)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.assertEqual(self.root.stat().st_dev, filesystem.stat().st_dev)
        self.repo = self.root / "repo"
        self.target = self.root / "target"
        self.target.mkdir()
        self.path = self.root / "cargo-messages.jsonl"
        self.executable = self.target / support.BINARY_NAME
        self.executable.write_bytes(b"unit-test executable bytes; never executed")
        self.executable.chmod(0o700)
        self.message = []
        for package, relative in support.PACKAGE_PATHS.items():
            directory = self.repo / "codex-rs" / relative
            (directory / "src").mkdir(parents=True)
            (directory / "Cargo.toml").write_text("[package]\nname = " + json.dumps(package) + "\n")
            (directory / "src/lib.rs").write_text("// unit fixture\n")
            (directory / "src/main.rs").write_text("// unit fixture\n")

    def messages(self, native):
        result = []
        for package, relative in support.PACKAGE_PATHS.items():
            if package == "codex-utils-hia-native" and not native:
                continue
            directory = self.repo / "codex-rs" / relative
            features = (sorted(support.NATIVE_BRIDGE_FEATURES)
                        if package == "codex-utils-hia-native" else
                        (["default"] if package == policy.PACKAGE else []) +
                        (["hia-native"] if native else []))
            result.append({
                "reason": "compiler-artifact",
                "package_id": "path+" + directory.as_uri() + "#" + package + "@0.0.0",
                "manifest_path": str(directory / "Cargo.toml"),
                "target": {"name": package.replace("-", "_"), "kind": ["lib"],
                           "crate_types": ["lib"], "src_path": str(directory / "src/lib.rs")},
                "features": features, "profile": {"test": False},
                "fresh": False, "executable": None, "filenames": []})
        binary = copy.deepcopy(result[0])
        binary["target"] = {
            "name": support.BINARY_NAME, "kind": ["bin"], "crate_types": ["bin"],
            "src_path": str(self.repo / "codex-rs/hepta-supervisor/src/main.rs"),
            "test": False}
        binary["executable"] = str(self.executable)
        binary["filenames"] = [str(self.executable)]
        result.extend([binary, {"reason": "build-finished", "success": True}])
        return result

    def save(self, values):
        self.path.write_text("".join(json.dumps(value) + "\n" for value in values))

    def admit(self, native):
        return support.admit_artifacts(self.repo, self.target, native, self.path)

    def bound_inputs(self):
        source = Path(__file__).resolve().parents[2]
        for name in support.SOURCE_HASHES:
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        (self.repo / "codex-rs/Cargo.lock").write_text("# unit fixture lock\n")
        config = self.root / "nextest.toml"
        original = (self.repo / "codex-rs/.config/nextest.toml").read_text()
        config.write_text("[store]\ndir = " + json.dumps(str(self.root / "store")) + "\n\n" + original)
        return config

    def test_current_default_and_native_artifacts_bind_exact_executable_bytes(self):
        for native in (False, True):
            with self.subTest(native=native):
                self.save(self.messages(native))
                record = self.admit(native)
                self.assertEqual(record["binary"]["sha256"],
                                 hashlib.sha256(self.executable.read_bytes()).hexdigest())
                self.assertEqual(record["binary"]["path"], str(self.executable))
                self.assertEqual(record["native"], native)
                command = support.support_command(native, self.target)
                self.assertIn("--locked", command)
                self.assertEqual(command[command.index("--bin") + 1], support.BINARY_NAME)
                self.assertEqual("--features" in command, native)

    def test_selection_build_replacement_keeps_the_admitted_support_binary(self):
        config = self.bound_inputs()
        self.save(self.messages(False))
        output = self.root / "output"
        output.mkdir()
        temporary = self.root / "t"
        temporary.mkdir(mode=0o700)
        environment = {**os.environ, "TMPDIR": str(temporary),
                       "CARGO_TARGET_DIR": str(self.target)}
        run = fixture.validate.Run(output)
        # This routing control emits known Cargo messages; it does not compile
        # or execute a product binary or claim a product qualification.
        command = [fixture.sys.executable, "-c",
                   "print(" + repr(self.path.read_text()) + ", end='')"]
        with patch.object(support, "support_command", return_value=command):
            prepared, dependencies, state = support.prepare_support(
                run, self.repo, False, config, environment, ())
        self.assertTrue(all(row["status"] == "passed" for row in dependencies))
        binary = state["support"]["binary"]
        preserved = Path(binary["path"])
        original = self.executable.read_bytes()
        self.assertNotEqual(preserved, self.executable)
        self.assertFalse(os.path.samefile(preserved, self.executable))
        self.assertEqual(preserved.read_bytes(), original)
        self.assertEqual(state["support"]["cargo_binary"]["path"], str(self.executable))
        self.assertEqual({prepared[key] for key in support.BIN_ENV_KEYS}, {str(preserved)})
        self.executable.write_bytes(b"later Cargo test build changed the public bin path")
        self.assertTrue(support.recheck(self.repo, config, prepared, state)["inputs_unchanged"])
        self.assertEqual(preserved.read_bytes(), original)
        preserved.write_bytes(b"unexpected change to the preserved helper")
        with self.assertRaisesRegex(ValueError, "executable changed"):
            support.recheck(self.repo, config, prepared, state)

    def test_wrong_source_profile_features_or_duplicate_helper_are_rejected(self):
        for change in ("source", "manifest", "test-profile", "test-target",
                       "qualification", "duplicate", "outside-target", "no-memory-library"):
            with self.subTest(change=change):
                values = self.messages(False)
                binary = values[-2]
                if change == "source":
                    binary["package_id"] = binary["package_id"].replace("/repo/", "/other/")
                elif change == "manifest":
                    binary["manifest_path"] = str(self.root / "elsewhere/Cargo.toml")
                elif change == "test-profile":
                    binary["profile"]["test"] = True
                elif change == "test-target":
                    binary["target"]["test"] = True
                elif change == "qualification":
                    binary["features"].append("qualification")
                elif change == "duplicate":
                    values.insert(-1, copy.deepcopy(binary))
                elif change == "outside-target":
                    binary["executable"] = str(self.root / "other-executable")
                    binary["filenames"] = [binary["executable"]]
                else:
                    values[1]["target"]["kind"] = ["custom-build"]
                self.save(values)
                with self.assertRaises(ValueError):
                    self.admit(False)

    def test_missing_native_dependency_closure_and_default_native_leak_are_rejected(self):
        original = self.messages(True)
        for missing in ("supervisor-restart", "supervisor-lifecycle", "cognitive-revision",
                        "operations-claim-transition", "operations-lease-snapshot",
                        "fd-transfer", "fd-sync"):
            with self.subTest(missing=missing):
                values = copy.deepcopy(original)
                bridge = next(item for item in values
                              if item.get("package_id", "").endswith("#codex-utils-hia-native@0.0.0"))
                bridge["features"].remove(missing)
                self.save(values)
                with self.assertRaisesRegex(ValueError, "dependency closure"):
                    self.admit(True)
        values = self.messages(False)
        values[1]["features"] = ["hia-native"]
        self.save(values)
        with self.assertRaisesRegex(ValueError, "feature route"):
            self.admit(False)

    def test_partial_failed_truncated_or_missing_helper_build_never_admits(self):
        values = self.messages(False)
        values[-1]["success"] = False
        self.save(values)
        with self.assertRaisesRegex(ValueError, "finish successfully"):
            self.admit(False)
        self.save(self.messages(False)[:-1])
        with self.assertRaises(ValueError):
            self.admit(False)
        with self.path.open("a") as stream:
            stream.write('{"reason":')
        with self.assertRaises(ValueError):
            self.admit(False)
        values = self.messages(False)
        del values[-2]
        self.save(values)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.admit(False)

    def test_support_recheck_detects_replaced_bytes_lock_and_configuration(self):
        config = self.bound_inputs()
        self.save(self.messages(False))
        state = {"inputs": support.source_record(self.repo, config),
                 "support": self.admit(False)}
        environment = {key: str(self.executable) for key in support.BIN_ENV_KEYS}
        self.assertTrue(support.recheck(self.repo, config, environment, state)["inputs_unchanged"])
        old_bytes = self.executable.read_bytes()
        self.executable.write_bytes(b"replaced support binary")
        with self.assertRaisesRegex(ValueError, "executable changed"):
            support.recheck(self.repo, config, environment, state)
        self.executable.write_bytes(old_bytes)
        lock = self.repo / "codex-rs/Cargo.lock"
        lock.write_text("# changed lock\n")
        with self.assertRaisesRegex(ValueError, "source, lock"):
            support.recheck(self.repo, config, environment, state)
        config.write_text(config.read_text().replace('terminate-after = 6', 'terminate-after = 60'))
        with self.assertRaisesRegex(ValueError, "original nextest"):
            support.source_record(self.repo, config)

    def test_changed_reviewed_source_and_symlink_helper_are_rejected(self):
        config = self.bound_inputs()
        source = self.repo / policy.SOURCE
        source.write_text(source.read_text() + "\n// changed\n")
        with self.assertRaisesRegex(ValueError, "renewed review"):
            support.source_record(self.repo, config)
        original = self.root / "real-file"
        original.write_bytes(self.executable.read_bytes())
        original.chmod(0o700)
        self.executable.unlink()
        self.executable.symlink_to(original)
        self.save(self.messages(False))
        with self.assertRaises(ValueError):
            self.admit(False)

    def test_private_socket_probe_binds_all_ten_paths_on_original_filesystem(self):
        temporary = self.root / "t"
        temporary.mkdir(mode=0o700)
        environment = {**os.environ, "TMPDIR": str(temporary),
                       "HEPTA_TEST_SOCKET_TMPDIR": "/unreviewed-old-root",
                       **{key: "/stale/helper" for key in support.BIN_ENV_KEYS}}
        prepared, record = support.prepare_environment(self.repo, environment, self.root)
        self.assertEqual(record["socket_binds"], 10)
        self.assertEqual(len(set(record["probe_paths"])), 10)
        self.assertEqual(record["filesystem_device"], temporary.stat().st_dev)
        self.assertEqual(record["execution_probe"], "passed")
        self.assertTrue(all(key not in prepared for key in support.BIN_ENV_KEYS))
        self.assertNotEqual(prepared["HEPTA_TEST_SOCKET_TMPDIR"], environment["HEPTA_TEST_SOCKET_TMPDIR"])
        self.assertTrue(all(Path(name).name.startswith("a") for name in record["probe_paths"]))
        self.assertTrue(all(not Path(name).exists() for name in record["probe_paths"]))

    def test_overlong_socket_root_fails_without_fallback(self):
        base = self.root / ("deep-" + "x" * 65)
        base.mkdir(mode=0o700)
        temporary = base / "t"
        temporary.mkdir(mode=0o700)
        environment = {**os.environ, "TMPDIR": str(temporary)}
        # Agentd preparation may already export this key in the outer CI job.
        environment.pop("HEPTA_TEST_SOCKET_TMPDIR", None)
        original = dict(environment)
        with self.assertRaises(OSError):
            support.prepare_environment(self.repo, environment, self.root)
        self.assertEqual(environment, original)
        self.assertNotIn("HEPTA_TEST_SOCKET_TMPDIR", environment)


    def test_extracted_child_sources_are_bound_before_support_admission(self):
        config = self.bound_inputs()
        for name in ['codex-rs/hepta-supervisor/build.rs', 'codex-rs/hepta-supervisor/src/bin/hepta-supervisor-paired-fixture.rs', 'codex-rs/hepta-supervisor/src/bin/paired_fixture_support/mod.rs', 'codex-rs/hepta-supervisor/src/bin/paired_fixture_support/agent_fixture.rs', 'codex-rs/hepta-supervisor/src/bin/paired_fixture_support/agent_fixture_tests.rs', 'codex-rs/hepta-supervisor/tests/support/paired_fixture.rs']:
            with self.subTest(source=name):
                source = self.repo / name
                original = source.read_bytes()
                source.write_bytes(original + b"\n// unexpected child source replacement\n")
                try:
                    with self.assertRaisesRegex(ValueError, "renewed review"):
                        support.source_record(self.repo, config)
                finally:
                    source.write_bytes(original)
                self.assertEqual(source.read_bytes(), original)



if __name__ == "__main__":
    unittest.main()
