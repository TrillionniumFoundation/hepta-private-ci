"""Exercise support admission with recorded f46 target metadata and synthetic files."""

import copy
import hashlib
import json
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
            executable.write_bytes(b"synthetic executable control: " + name.encode())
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


if __name__ == "__main__":
    unittest.main()
