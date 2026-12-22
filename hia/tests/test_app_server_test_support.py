"""Exercise support admission with recorded f46 target metadata and synthetic files."""

import copy
import hashlib
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app_server_test_support as support


FIXTURE = Path(__file__).with_name("fixtures") / "app_server_f46_support.json"


class AppSupport(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="app-support-", dir="/tmp")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.repo = self.root / "repo"
        self.target = self.root / "target"
        (self.repo / "codex-rs").mkdir(parents=True)
        self.target.mkdir()
        self.path = self.root / "cargo.jsonl"

    def messages(self, native):
        data = json.loads(FIXTURE.read_text())
        self.assertEqual(data["source_revision"], "f46cb805edc6235d354ec45ae23ee1a82d681cd7")
        self.assertEqual(data["source_record_sha256"],
                         "1a149ffd07594799e5e48b92c2369e30c2093fc2907678e6d6bd1cbe4690145d")
        result = []
        for row in data["records"]:
            source = self.repo / "codex-rs" / row["source"]
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("// synthetic parser control; never built\n")
            name = row["target"]["name"]
            directory = source
            for _ in Path(row["source"]).parts[1:]:
                directory = directory.parent
            executable = self.target / name
            header = bytearray(64)
            header[:7] = b"\x7fELF\x02\x01\x01"
            header[16:24] = (3).to_bytes(2, "little") + (62).to_bytes(2, "little") + (1).to_bytes(4, "little")
            header[52:54] = (64).to_bytes(2, "little")
            executable.write_bytes(header + b"synthetic ELF header control: " + name.encode())
            executable.chmod(0o700)
            features = row["features"]
            if row["package"] == support.fixture.PACKAGE:
                features = ["default", "hia-native"] if native else ["default"]
            result.append({"reason": "compiler-artifact", "package_id":
                           "path+file://" + str(directory) + "#" + row["package"] + "@0.0.0",
                           "target": {**row["target"], "src_path": str(source)},
                           "features": features, "profile": row["profile"], "fresh": False,
                           "executable": str(executable), "filenames": [str(executable)]})
        for package in (support.fixture.PACKAGE, "codex-hepta-memory", "codex-hepta-operations",
                        *(["codex-utils-hia-native"] if native else [])):
            directory = self.repo / "codex-rs" / support.PACKAGE_PATHS[package]
            source = directory / "src/lib.rs"
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("// synthetic dependency metadata control\n")
            if package == support.fixture.PACKAGE:
                features = ["default", "hia-native"] if native else ["default"]
            elif package == "codex-utils-hia-native":
                features = sorted(support.NATIVE_BRIDGE_FEATURES)
            else:
                features = ["hia-native"] if native else []
            result.append({"reason": "compiler-artifact", "package_id":
                           "path+file://" + str(directory) + "#" + package + "@0.0.0",
                           "target": {"name": package.replace("-", "_"), "kind": ["lib"],
                                      "crate_types": ["lib"], "src_path": str(source)},
                           "features": features, "profile": {"test": False}, "fresh": False,
                           "executable": None, "filenames": []})
        return result + [{"reason": "build-finished", "success": True}]

    def admit(self, messages, native=False):
        self.path.write_text("".join(json.dumps(row) + "\n" for row in messages))
        return support.admit_artifacts(self.repo, self.target, native, self.path)

    def test_both_modes_require_the_nine_recorded_same_source_binaries(self):
        for native in (False, True):
            with self.subTest(native=native):
                result = self.admit(self.messages(native), native)
                self.assertEqual(len(result["binaries"]), 9)
                self.assertEqual(set(result["binaries"]), set(support.SUPPORT))
                self.assertEqual(result["native"], native)

    def test_failed_truncated_or_duplicate_build_finished_is_rejected(self):
        rows = self.messages(False)
        for value in (rows[:-1], rows[:-1] + [{"reason": "build-finished", "success": False}],
                      rows + [rows[-1]]):
            with self.assertRaisesRegex(ValueError, "finish successfully"):
                self.admit(value)
        self.path.write_text(json.dumps(rows[0]) + "\n{truncated")
        with self.assertRaises(json.JSONDecodeError):
            support.admit_artifacts(self.repo, self.target, False, self.path)

    def test_missing_stdio_duplicate_and_other_checkout_are_rejected(self):
        rows = self.messages(False)
        bad = [row for row in rows if row.get("target", {}).get("name") != "test_stdio_server"]
        with self.assertRaisesRegex(ValueError, "all nine"):
            self.admit(bad)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.admit(rows[:-1] + [rows[0], rows[-1]])
        bad = copy.deepcopy(rows)
        bad[0]["package_id"] = "path+file:///other/checkout#codex-cli@0.0.0"
        with self.assertRaisesRegex(ValueError, "another checkout"):
            self.admit(bad)

    def test_native_dependency_closure_and_default_contamination_are_rejected(self):
        for feature in sorted(support.NATIVE_BRIDGE_FEATURES):
            rows = self.messages(True)
            unit = next(row for row in rows if row.get("target", {}).get("name") == "codex_utils_hia_native")
            unit["features"].remove(feature)
            with self.assertRaisesRegex(ValueError, "closure is missing"):
                self.admit(rows, True)
        rows = self.messages(False)
        unit = next(row for row in rows if row.get("target", {}).get("name") == "codex_hepta_memory")
        unit["features"] = ["hia-native"]
        with self.assertRaisesRegex(ValueError, "feature route differs"):
            self.admit(rows)

    def test_wrong_app_mode_test_profile_and_qualification_feature_are_rejected(self):
        for change in ("mode", "test", "qualification"):
            rows = self.messages(False)
            unit = next(row for row in rows if row.get("target", {}).get("name") == "codex-app-server")
            if change == "mode":
                unit["features"].append("hia-native")
            elif change == "test":
                unit["profile"]["test"] = True
            else:
                unit["features"].append("qualification-cognitive-write")
            with self.assertRaises(ValueError):
                self.admit(rows)

    def test_outside_target_or_symlink_binary_is_rejected(self):
        rows = self.messages(False)
        bad = copy.deepcopy(rows)
        bad[0]["executable"] = "/unbound/stale-binary"
        bad[0]["filenames"] = [bad[0]["executable"]]
        with self.assertRaisesRegex(ValueError, "this Cargo artifact"):
            self.admit(bad)
        path = Path(rows[0]["executable"])
        original = path.with_suffix(".original")
        path.rename(original)
        path.symlink_to(original)
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.admit(rows)

    def test_recheck_rejects_changed_helper_bytes_and_runtime_alias(self):
        admitted = self.admit(self.messages(False))
        zsh = self.root / "zsh"
        zsh.write_bytes(b"synthetic zsh control")
        state = {"inputs": {"same": True}, "support": admitted, "zsh": support.file_record(zsh)}
        environment = {}
        for name, record in admitted["binaries"].items():
            for key in support.env_keys(name):
                environment[key] = record["path"]
        with mock.patch.object(support, "source_record", return_value={"same": True}):
            self.assertTrue(support.recheck(self.repo, self.path, environment, state)["inputs_unchanged"])
            key = "CARGO_BIN_EXE_test_stdio_server"
            wrong = {**environment, key: "/stale/sibling"}
            with self.assertRaisesRegex(ValueError, "binding changed"):
                support.recheck(self.repo, self.path, wrong, state)
            Path(admitted["binaries"]["test_stdio_server"]["path"]).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "binding changed"):
                support.recheck(self.repo, self.path, environment, state)

    def test_real_private_unix_socket_geometry_and_alias_cleanup(self):
        temporary = self.root / "tmp"
        temporary.mkdir(mode=0o700)
        environment = {"TMPDIR": str(temporary), "CARGO_BIN_EXE_codex_app_server": "/stale",
                       "CODEX_SANDBOX_NETWORK_DISABLED": "original-value"}
        prepared, record = support.prepare_environment(environment, self.root, "app")
        self.assertEqual(record["socket_bind"], "passed")
        self.assertNotIn("CARGO_BIN_EXE_codex_app_server", prepared)
        self.assertEqual(prepared["CODEX_SANDBOX_NETWORK_DISABLED"], "original-value")

    def test_build_command_preserves_original_profiles_and_both_consumer_features(self):
        command = support.support_command(True, self.target)
        self.assertNotIn("--profile", command)
        self.assertNotIn("--release", command)
        self.assertEqual(command.count("--bin"), 9)
        self.assertEqual(command[command.index("--features") + 1],
                         "codex-app-server/hia-native,codex-hepta-memory/hia-native")

    def test_source_admission_resolves_cargo_discovery_and_explicit_overrides(self):
        # Exercise the real source-record path, not only compiler-artifact JSON.
        paths = set(support.SOURCE_HASHES)
        paths.update("codex-rs/" + directory + "/" + source
                     for _, directory, source in support.SUPPORT.values())
        paths.update("codex-rs/" + directory + "/src/lib.rs"
                     for directory in support.DEPENDENCIES.values())
        paths.add("codex-rs/Cargo.lock")
        for name in paths:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic source-record control\n")
        workspace = self.repo / "codex-rs/Cargo.toml"
        workspace.write_text('[workspace.package]\nedition = "2024"\n')
        original = self.repo / "codex-rs/.config/nextest.toml"
        original.write_text('[profile.local]\nretries = 0\n')
        config = self.root / "nextest.toml"
        config.write_text('[store]\ndir = ' + json.dumps(str(self.root / "store"))
                          + '\n' + original.read_text())
        for package, directory in support.PACKAGE_PATHS.items():
            manifest = self.repo / "codex-rs" / directory / "Cargo.toml"
            text = '[package]\nname = ' + json.dumps(package) + '\nedition.workspace = true\n'
            for name, (owner, _, source) in support.SUPPORT.items():
                if owner == package and name != "test_stdio_server":
                    text += '\n[[bin]]\nname = ' + json.dumps(name) + '\npath = ' + json.dumps(source) + '\n'
            manifest.write_text(text + '\n[lib]\ndoctest = false\n')
        expected = {name: hashlib.sha256((self.repo / name).read_bytes()).hexdigest()
                    for name in support.SOURCE_HASHES}
        manifest = self.repo / "codex-rs/rmcp-client/Cargo.toml"
        original_manifest = manifest.read_text()
        explicit = '\n[[bin]]\nname = "test_stdio_server"\npath = "src/bin/test_stdio_server.rs"\n'
        with mock.patch.object(support, "SOURCE_HASHES", expected):
            result = support.source_record(self.repo, config)
            self.assertIn("codex-rs/Cargo.toml", result["sources"])
            for text in (original_manifest.replace('[package]\n', '[package]\nautobins = false\n'),
                         original_manifest + explicit.replace('src/bin/test_stdio_server.rs', 'src/wrong.rs'),
                         original_manifest + explicit + explicit):
                with self.subTest(manifest=text):
                    manifest.write_text(text)
                    with self.assertRaisesRegex(ValueError, "target differs: test_stdio_server"):
                        support.source_record(self.repo, config)
            manifest.write_text(original_manifest.replace('[package]\n', '[package]\nautobins = false\n')
                                + explicit)
            support.source_record(self.repo, config)
            manifest.write_text(original_manifest)
            workspace.write_text('[workspace.package]\nedition = "2015"\n')
            with self.assertRaisesRegex(ValueError, "target differs: test_stdio_server"):
                support.source_record(self.repo, config)
            manifest.write_text(original_manifest.replace('[package]\n', '[package]\nautobins = true\n'))
            support.source_record(self.repo, config)


    def test_non_elf_cargo_artifact_is_rejected(self):
        messages = self.messages(False)
        (self.target / "codex").write_bytes(b"not a compiled ELF")
        with self.assertRaisesRegex(ValueError, "Linux x86-64 ELF"):
            self.admit(messages)

    def test_frozen_helpers_survive_a_later_cargo_profile_rebuild(self):
        admitted = self.admit(self.messages(False))
        frozen = support.freeze_artifacts(admitted, self.root / "frozen")
        zsh = self.root / "zsh"
        zsh.write_bytes(b"synthetic zsh control")
        state = {"inputs": {"same": True}, "support": frozen, "zsh": support.file_record(zsh)}
        env = {key: row["path"] for name, row in frozen["binaries"].items()
               for key in support.env_keys(name)}
        for name, original in admitted["binaries"].items():
            path = Path(original["path"])
            copied = Path(frozen["binaries"][name]["path"])
            self.assertNotEqual(path.stat().st_ino, copied.stat().st_ino)
            path.write_bytes(b"a later Cargo feature graph rebuilt this path")
            self.assertEqual(support.file_record(copied)["sha256"], original["sha256"])
        with mock.patch.object(support, "source_record", return_value={"same": True}):
            self.assertTrue(support.recheck(self.repo, self.path, env, state)["inputs_unchanged"])
            copied = Path(frozen["binaries"]["test_stdio_server"]["path"])
            copied.chmod(0o700)
            copied.write_bytes(b"unadmitted replacement")
            with self.assertRaisesRegex(ValueError, "binding changed"):
                support.recheck(self.repo, self.path, env, state)

    def test_actual_runtime_child_gets_frozen_bindings_and_duplicate_runs_are_rejected(self):
        admitted = self.admit(self.messages(False))
        frozen = support.freeze_artifacts(admitted, self.root / "frozen")
        zsh = self.root / "zsh"
        zsh.write_bytes(b"synthetic zsh control")
        state = {"inputs": {"same": True}, "support": frozen, "zsh": support.file_record(zsh)}
        probe = self.target / "runtime-probe"
        probe.write_text(
            "#!/usr/bin/python3\nimport json,os,pathlib,stat,subprocess,tempfile\n"
            "observed={k:v for k,v in os.environ.items() if k.startswith('CARGO_BIN_EXE_')}\n"
            "with tempfile.TemporaryDirectory() as temp:\n"
            " p=pathlib.Path(temp);(p/'state').mkdir(mode=0o777);(p/'fact').write_text('value')\n"
            " child=subprocess.check_output(['/usr/bin/python3','-c',"
            "'import os;print(os.umask(0o077))'],text=True)\n"
            " observed['_fixture']={'mask':os.umask(0o077),"
            "'directory_mode':stat.S_IMODE((p/'state').stat().st_mode),"
            "'file_mode':stat.S_IMODE((p/'fact').stat().st_mode),'child_mask':int(child)}\n"
            "print(json.dumps(observed,sort_keys=True))\n")
        probe.chmod(0o700)
        binary, case = support.fixture.PACKAGE + "::runtime-control", "binding::echo"
        inventory = self.root / "selection.json"
        inventory.write_text(json.dumps({"rust-suites": {binary: {"binary-path": str(probe)}}}))
        selection = {"inventory": str(inventory),
                     "inventory_sha256": support.file_record(inventory)["sha256"],
                     "selected_test_ids": [[binary, case]]}
        environment = {key: value for key, value in os.environ.items()
                       if not (key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER"))}
        environment.pop("CARGO_BUILD_TARGET", None)
        environment.update({key: row["path"] for name, row in frozen["binaries"].items()
                            for key in support.env_keys(name)})
        with mock.patch.object(support.subprocess, "check_output",
                               return_value="host: x86_64-unknown-linux-gnu\n"):
            support.bind_runtime(self.repo, environment, state, selection, self.root)
        runtime = state["runtime"]
        # Emulate nextest replacing inherited CARGO_BIN_EXE variables immediately
        # before its target runner. The real subprocess must observe the frozen paths.
        actual_environment = {**environment, **{
            key: row["path"] for name, row in admitted["binaries"].items()
            for key in support.env_keys(name)}}
        for listing in (["--list", "--format", "terse"], ["--list", "--format=terse"]):
            subprocess.run([runtime["wrapper"]["path"], str(probe), *listing],
                           env=actual_environment, capture_output=True, timeout=10, check=True)
        self.assertFalse(Path(runtime["audit"]).exists())
        for invalid in (["--list", "--format", "json"], ["--list", "--format"],
                        ["--list", "--format", "terse", "--format=terse"],
                        ["--list", "--format", "terse", case]):
            rejected = subprocess.run([runtime["wrapper"]["path"], str(probe), *invalid],
                                      env=actual_environment, capture_output=True, timeout=10)
            self.assertNotEqual(rejected.returncode, 0)
        self.assertFalse(Path(runtime["audit"]).exists())
        for invalid in (["--exact"], ["--exact", case, "extra-case"],
                        ["--exact", case, "--exact"], ["--exact", case, "--list"],
                        ["--exact", case, "--nocapture", "--nocapture"],
                        ["--exact", "unadmitted::case"]):
            rejected = subprocess.run([runtime["wrapper"]["path"], str(probe), *invalid],
                                      env=actual_environment, capture_output=True, timeout=10)
            self.assertNotEqual(rejected.returncode, 0)
        self.assertFalse(Path(runtime["audit"]).exists())
        command = [runtime["wrapper"]["path"], str(probe), "--exact", case, "--nocapture"]
        completed = subprocess.run(command, env=actual_environment, capture_output=True,
                                   text=True, timeout=10, check=True, umask=0o002)
        observed = json.loads(completed.stdout)
        self.assertEqual(observed["_fixture"], {"mask": 0o077, "directory_mode": 0o700,
                                               "file_mode": 0o600, "child_mask": 0o077})
        for name, row in frozen["binaries"].items():
            for key in support.env_keys(name):
                self.assertEqual(observed[key], row["path"])
        with mock.patch.object(support, "source_record", return_value={"same": True}):
            result = support.recheck(self.repo, self.path, environment, state, completed=True)
            self.assertEqual(result["runtime"]["actual_bound_tests"], 1)
            prefix = "default-" + support.fixture.PACKAGE
            logs = self.root / "logs"
            logs.mkdir()
            (logs / (prefix + "-selection.stdout")).write_bytes(inventory.read_bytes())
            receipt = support.replay_runtime(self.root, prefix, selection, frozen, result)
            self.assertEqual(receipt, {"actual_bound_tests": 1, "frozen_helpers": 9})
            metadata = Path(runtime["metadata"]["path"])
            original = metadata.read_bytes()
            metadata.chmod(0o600)
            metadata.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "transported runtime bytes"):
                support.replay_runtime(self.root, prefix, selection, frozen, result)
            metadata.write_bytes(original)
            metadata.chmod(0o400)
            # Both real libtest argument orders must bind the same admitted case;
            # the repeated execution still fails the unchanged one-run inventory.
            subprocess.run([runtime["wrapper"]["path"], str(probe), case, "--exact"],
                           env=actual_environment, capture_output=True, timeout=10, check=True)
            with self.assertRaisesRegex(ValueError, "complete compiled selection"):
                support.recheck(self.repo, self.path, environment, state, completed=True)


    def test_current_repository_sources_and_original_local_configuration_are_admitted(self):
        repo = Path(__file__).resolve().parents[2]
        name = "codex-rs/.config/nextest.toml"
        original = (repo / name).read_text()
        config = self.root / "actual-nextest.toml"
        prefix = '[store]\ndir = ' + json.dumps(str(self.root / "actual-store")) + '\n\n'
        config.write_text(prefix + original)
        result = support.source_record(repo, config)
        self.assertEqual(result["sources"][name]["sha256"], support.SOURCE_HASHES[name])
        self.assertEqual(result["configuration"], support.file_record(config))
        # Reproduce the actual stale 651 identity against the current repository;
        # synthetic manifest fixtures alone could not detect this missing update.
        stale = {**support.SOURCE_HASHES, name:
                 "e3877c879be3d52d2913bffab31aa9b2e11d51061d01e9b01355ae9906e6e8d1"}
        with mock.patch.object(support, "SOURCE_HASHES", stale):
            with self.assertRaisesRegex(ValueError, "source needs renewed review"):
                support.source_record(repo, config)
        for old, changed in (
            ('slow-timeout = { period = "30s", terminate-after = 2 }',
             'slow-timeout = { period = "30s", terminate-after = 3 }'),
            ('retries = 1', 'retries = 2'),
            ('[test-groups.app_server_integration_local]\nmax-threads = 4',
             '[test-groups.app_server_integration_local]\nmax-threads = 3'),
            ("filter = 'package(codex-app-server) & kind(test)'",
             "filter = 'package(codex-core) & kind(test)'"),
        ):
            with self.subTest(unreviewed_configuration=changed):
                self.assertIn(old, original)
                config.write_text(prefix + original.replace(old, changed, 1))
                with self.assertRaisesRegex(ValueError, "original nextest configuration"):
                    support.source_record(repo, config)
        config.write_text(prefix + original)
        support.source_record(repo, config)


if __name__ == "__main__":
    unittest.main()
