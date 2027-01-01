"""Core helper/parser/runtime controls. Synthetic ELFs never qualify Rust."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core_test_support as support
import qualification_custody as custody


class CoreSupportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(
            prefix="core-support-", dir=os.environ.get("HIA_VALIDATION_TMP_ROOT", "/tmp")
        )
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        self.target = self.root / "target"
        (self.repo / "codex-rs").mkdir(parents=True)
        self.target.mkdir()
        (self.root / "logs").mkdir()
        self.path = self.root / "logs/default-codex-core-support-build.stdout"

    def messages(self, native=False):
        rows = []
        header = bytearray(64)
        header[:7] = b"\x7fELF\x02\x01\x01"
        header[16:24] = (3).to_bytes(2, "little") + (62).to_bytes(2, "little") + (1).to_bytes(4, "little")
        header[52:54] = (64).to_bytes(2, "little")
        for name, (package, directory, relative) in support.SUPPORT.items():
            source = self.repo / "codex-rs" / directory / relative
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("// synthetic Cargo parser input; never compiled\n")
            executable = self.target / name
            executable.write_bytes(header + b"synthetic unexecuted parser control: " + name.encode())
            executable.chmod(0o700)
            rows.append({"reason": "compiler-artifact", "package_id":
                         "path+file://" + str(self.repo / "codex-rs" / directory) + "#" + package + "@0.0.0",
                         "manifest_path": str(self.repo / "codex-rs" / directory / "Cargo.toml"),
                         "target": {"name": name, "kind": ["bin"], "crate_types": ["bin"], "src_path": str(source)},
                         "features": ["hia-native"] if native and package in ("codex-cli", "codex-exec") else [],
                         "profile": {"test": False}, "fresh": False,
                         "executable": str(executable), "filenames": [str(executable)]})
        directory = self.repo / "codex-rs/core"
        source = directory / "src/lib.rs"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("// synthetic Core library metadata\n")
        rows.append({"reason": "compiler-artifact", "package_id":
                     "path+file://" + str(directory) + "#codex-core@0.0.0",
                     "target": {"name": "codex_core", "kind": ["lib"], "crate_types": ["lib"], "src_path": str(source)},
                     "features": ["hia-native"] if native else [], "profile": {"test": False},
                     "fresh": False, "executable": None, "filenames": []})
        output = self.target / "build/bwrap/out"
        output.mkdir(parents=True, exist_ok=True)
        rows.append({"reason": "build-script-executed", "package_id":
                     "path+file://" + str(self.repo / "codex-rs/bwrap") + "#codex-bwrap@0.0.0",
                     "cfgs": ["bwrap_available"], "out_dir": str(output)})
        return rows + [{"reason": "build-finished", "success": True}]

    def admit(self, rows, native=False):
        self.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return support.admit_artifacts(self.repo, self.target, native, self.path)

    def test_both_modes_bind_all_eight_actual_manifest_roles(self):
        for native in (False, True):
            with self.subTest(native=native):
                result = self.admit(self.messages(native), native)
                self.assertEqual(set(result["binaries"]), set(support.SUPPORT))
                self.assertEqual(len(result["binaries"]), 8)
                self.assertEqual(result["native"], native)
                self.assertIn("bwrap_available", result["bwrap_build"]["cfgs"])

    def test_each_missing_binary_duplicate_or_other_checkout_is_rejected(self):
        rows = self.messages()
        for name in support.SUPPORT:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "all eight"):
                self.admit([row for row in rows if row.get("target", {}).get("name") != name])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.admit(rows[:-1] + [rows[0], rows[-1]])
        wrong = copy.deepcopy(rows)
        wrong[0]["package_id"] = "path+file:///another/source#codex-bwrap@0.0.0"
        with self.assertRaisesRegex(ValueError, "another checkout"):
            self.admit(wrong)

    def test_failed_partial_or_duplicate_cargo_completion_is_rejected(self):
        rows = self.messages()
        for changed in (rows[:-1], rows + [rows[-1]], rows[:-1] + [{"reason": "build-finished", "success": False}]):
            with self.assertRaisesRegex(ValueError, "finish successfully"):
                self.admit(changed)
        self.path.write_text(json.dumps(rows[0]) + "\n{partial")
        with self.assertRaises(json.JSONDecodeError):
            support.admit_artifacts(self.repo, self.target, False, self.path)

    def test_core_cli_and_exec_mode_test_profile_and_unknown_feature_are_rejected(self):
        for native in (False, True):
            for package in ("codex-core", "codex-cli", "codex-exec"):
                rows = self.messages(native)
                row = next(row for row in rows if row.get("package_id", "").endswith("#" + package + "@0.0.0"))
                row["features"] = [] if native else ["hia-native"]
                with self.assertRaisesRegex(ValueError, "feature route differs"):
                    self.admit(rows, native)
        for native in (False, True):
            for package in support.PACKAGE_PATHS:
                rows = self.messages(native)
                row = next(row for row in rows if row.get("package_id", "").endswith("#" + package + "@0.0.0"))
                row["features"].append("unreviewed-extra")
                with self.subTest(native=native, package=package), self.assertRaisesRegex(ValueError, "feature route differs"):
                    self.admit(rows, native)
        for key, value in (("features", ["qualification-cognitive-write"]), ("profile", {"test": True})):
            rows = self.messages()
            rows[0][key] = value
            with self.assertRaisesRegex(ValueError, "test/qualification"):
                self.admit(rows)

    def test_bubblewrap_stub_or_unbound_build_output_is_rejected(self):
        for change in ("missing", "disabled", "outside", "duplicate"):
            rows = self.messages()
            script = rows[-2]
            if change == "missing":
                rows.remove(script)
            elif change == "disabled":
                script["cfgs"] = []
            elif change == "outside":
                script["out_dir"] = "/outside-target"
            else:
                rows.insert(-1, copy.deepcopy(script))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "bubblewrap"):
                self.admit(rows)

    def test_wrong_elf_foreign_target_and_symlink_are_rejected(self):
        rows = self.messages()
        Path(rows[0]["executable"]).write_bytes(b"not an ELF")
        with self.assertRaisesRegex(ValueError, "ELF"):
            self.admit(rows)
        rows = self.messages()
        rows[0]["executable"] = "/outside-target/bwrap"
        rows[0]["filenames"] = [rows[0]["executable"]]
        with self.assertRaisesRegex(ValueError, "this Cargo artifact"):
            self.admit(rows)
        rows = self.messages()
        path = Path(rows[0]["executable"])
        saved = path.with_suffix(".saved")
        path.rename(saved)
        path.symlink_to(saved)
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.admit(rows)

    def test_frozen_helpers_survive_later_cache_linking_but_not_copy_drift(self):
        admitted = self.admit(self.messages())
        frozen = support.freeze_artifacts(admitted, self.root / "frozen")
        for name in support.SUPPORT:
            original, copy_record = admitted["binaries"][name], frozen["binaries"][name]
            self.assertNotEqual(original["path"], copy_record["path"])
            self.assertEqual(copy_record["mode"], 0o500)
            self.assertEqual(copy_record["sha256"], original["sha256"])
            Path(original["path"]).write_bytes(b"later Cargo link, original evidence remains recorded")
            self.assertEqual(support.file_record(copy_record["path"])["sha256"], original["sha256"])
        environment = {key: row["path"] for name, row in frozen["binaries"].items() for key in support.env_keys(name)}
        zsh = self.root / "zsh"
        zsh.write_bytes(b"isolated parser control")
        state = {"inputs": {}, "support": frozen, "zsh": support.file_record(zsh)}
        with mock.patch.object(support, "source_record", return_value={}):
            self.assertTrue(support.recheck(self.repo, self.path, environment, state)["inputs_unchanged"])
            Path(frozen["binaries"]["test_stdio_server"]["path"]).chmod(0o700)
            with self.assertRaisesRegex(ValueError, "binding changed"):
                support.recheck(self.repo, self.path, environment, state)

    def test_complete_current_inventory_cannot_drop_ignored_or_new_cases(self):
        inventory = self.root / "inventory.json"
        inventory.write_text(json.dumps({"rust-suites": {"codex-core": {"testcases": {
            "ordinary": {"ignored": False}, "ignored-original": {"ignored": True}, "new-current": {"ignored": False}}}}}))
        ids = [["codex-core", name] for name in ("ignored-original", "new-current", "ordinary")]
        retained = {"status": "passed", "result": {"inventory": support.file_record(inventory), "compiled_test_ids": ids}}
        self.assertEqual(support.complete_selection(retained)["selected_test_ids"], ids)
        for changed in (ids[:-1], ids + [ids[0]], [["codex-core", "foreign"]]):
            bad = copy.deepcopy(retained)
            bad["result"]["compiled_test_ids"] = changed
            with self.assertRaises(ValueError):
                support.complete_selection(bad)
        with self.assertRaisesRegex(ValueError, "complete current"):
            support.complete_selection({"status": "failed"})

    def test_private_socket_probe_preserves_unrelated_sandbox_environment(self):
        temp = self.root / "tmp"
        temp.mkdir(mode=0o700)
        env = {"TMPDIR": str(temp), "CODEX_SANDBOX_NETWORK_DISABLED": "unchanged",
               "CARGO_BIN_EXE_test_stdio_server": "/stale", "CODEX_SANDBOX": "unchanged"}
        prepared, proof = support.prepare_environment(env, self.root, "core")
        self.assertEqual(proof["socket_bind"], "passed")
        self.assertNotIn("CARGO_BIN_EXE_test_stdio_server", prepared)
        self.assertEqual(prepared["CODEX_SANDBOX_NETWORK_DISABLED"], "unchanged")
        self.assertEqual(prepared["CODEX_SANDBOX"], "unchanged")
        self.assertEqual(env["CARGO_BIN_EXE_test_stdio_server"], "/stale")

    def test_build_command_uses_real_native_feature_and_original_profile(self):
        for native in (False, True):
            command = support.support_command(native, self.target)
            self.assertEqual(command.count("--bin"), 8)
            self.assertIn("--locked", command)
            self.assertNotIn("--release", command)
            self.assertNotIn("--profile", command)
            self.assertNotIn("codex-exec/hia-native", command)
            self.assertEqual("--features" in command, native)
            if native:
                self.assertEqual(command[command.index("--features") + 1], "codex-cli/hia-native")

    def test_source_manifest_configuration_and_hash_guards_remain_strict(self):
        # Materialize explicit parser fixtures; no invented Cargo result is run.
        files = set(support.SOURCE_HASHES)
        files.update("codex-rs/" + directory + "/Cargo.toml" for directory in support.PACKAGE_PATHS.values())
        files.update("codex-rs/" + directory + "/" + source for _, directory, source in support.SUPPORT.values())
        files.update(("codex-rs/core/src/lib.rs", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock"))
        for name in files:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture source bytes\n")
        (self.repo / "codex-rs/Cargo.toml").write_text('[workspace.package]\nedition="2024"\n')
        for package, directory in support.PACKAGE_PATHS.items():
            manifest = '[package]\nname=' + json.dumps(package) + '\nedition.workspace=true\n'
            for name, (owner, _, source) in support.SUPPORT.items():
                if owner == package and package != "codex-rmcp-client":
                    manifest += '[[bin]]\nname=' + json.dumps(name) + '\npath=' + json.dumps(source) + '\n'
            if package == "codex-cli":
                manifest += '[features]\nhia-native=["codex-core/hia-native","codex-exec/hia-native"]\n'
            elif package == "codex-exec":
                manifest += '[features]\nhia-native=["codex-core/hia-native"]\n'
            elif package == support.PACKAGE:
                manifest += '[features]\nhia-native=["codex-api/hia-native"]\n'
            (self.repo / "codex-rs" / directory / "Cargo.toml").write_text(manifest)
        original = self.repo / "codex-rs/.config/nextest.toml"
        original.write_text('[profile.local]\nretries=0\nslow-timeout={period="60s",terminate-after=1}\n')
        config = self.root / "nextest.toml"
        config.write_text('[store]\ndir=' + json.dumps(str(self.root / "junit")) + '\n' + original.read_text())
        pins = {name: hashlib.sha256((self.repo / name).read_bytes()).hexdigest() for name in support.SOURCE_HASHES}
        with mock.patch.object(support, "SOURCE_HASHES", pins):
            self.assertTrue(support.source_record(self.repo, config)["sources"])
            for package, feature in (("cli", "codex-exec/hia-native"), ("exec", "codex-core/hia-native")):
                manifest = self.repo / "codex-rs" / package / "Cargo.toml"
                original_manifest = manifest.read_text()
                manifest.write_text(original_manifest.replace(json.dumps(feature), '"unforwarded"'))
                with self.subTest(package=package), self.assertRaisesRegex(ValueError, "native feature"):
                    support.source_record(self.repo, config)
                manifest.write_text(original_manifest)
            config.write_text(config.read_text().replace('60s', '61s'))
            with self.assertRaisesRegex(ValueError, "original nextest"):
                support.source_record(self.repo, config)
            config.write_text(config.read_text().replace('61s', '60s'))
            rmcp = self.repo / "codex-rs/rmcp-client/Cargo.toml"
            rmcp.write_text(rmcp.read_text().replace('edition.workspace=true', 'edition.workspace=true\nautobins=false'))
            with self.assertRaisesRegex(ValueError, "manifest target differs"):
                support.source_record(self.repo, config)
            rmcp.write_text(rmcp.read_text().replace('\nautobins=false', ''))
            for name in pins:
                path = self.repo / name
                prior = path.read_bytes()
                path.write_bytes(prior + b'\n')
                with self.subTest(path=name), self.assertRaisesRegex(ValueError, "renewed review"):
                    support.source_record(self.repo, config)
                path.write_bytes(prior)

    def test_real_runtime_child_gets_frozen_paths_after_nextest_overrides(self):
        admitted = self.admit(self.messages())
        frozen = support.freeze_artifacts(admitted, self.root / "frozen")
        state = {"support": frozen}
        probe = self.target / "runtime-probe"
        probe.write_text("#!/usr/bin/python3\nimport json,os\nprint(json.dumps({k:v for k,v in os.environ.items() if k.startswith('CARGO_BIN_EXE_')}))\n")
        probe.chmod(0o700)
        inventory = self.root / "logs/default-codex-core-compiled-custody.stdout"
        binary, case = "codex-core::runtime-control", "binding::echo"
        inventory.write_text(json.dumps({"rust-suites": {binary: {"binary-path": str(probe), "testcases": {case: {"ignored": False}}}}}))
        selected = {"inventory": str(inventory), "inventory_sha256": support.file_record(inventory)["sha256"], "selected_test_ids": [[binary, case]]}
        environment = {key: value for key, value in os.environ.items() if not (key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER"))}
        environment.pop("CARGO_BUILD_TARGET", None)
        environment.update({key: row["path"] for name, row in frozen["binaries"].items() for key in support.env_keys(name)})
        with mock.patch.object(support.subprocess, "check_output", return_value="host: x86_64-unknown-linux-gnu\n"):
            support.bind_runtime(self.repo, environment, state, selected, self.root, "default-codex-core")
        runtime = state["runtime"]
        inherited = {**environment, **{key: row["path"] for name, row in admitted["binaries"].items() for key in support.env_keys(name)}}
        command = [runtime["wrapper"]["path"], str(probe), "--exact", case, "--nocapture"]
        completed = subprocess.run(command, env=inherited, capture_output=True, text=True, timeout=10, check=True)
        observed = json.loads(completed.stdout)
        for name, row in frozen["binaries"].items():
            for key in support.env_keys(name):
                self.assertEqual(observed[key], row["path"])
        post = {"runtime": support.recheck_runtime(environment, runtime, True),
                "binaries": {name: support.file_record(row["path"]) for name, row in frozen["binaries"].items()}}
        replayed = support.replay_runtime(self.root, "default-codex-core", selected, frozen, post)
        self.assertEqual(replayed, {"actual_bound_tests": 1, "frozen_helpers": 8})
        foreign = {**selected, "inventory": str(self.root / "logs/unadmitted.stdout")}
        with self.assertRaisesRegex(ValueError, "not its admitted current stage"):
            support.replay_runtime(self.root, "default-codex-core", foreign, frozen, post)
        self.path.write_text(self.path.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "Cargo message bytes"):
            support.replay_runtime(self.root, "default-codex-core", selected, frozen, post)
        subprocess.run(command, env=inherited, capture_output=True, timeout=10, check=True)
        with self.assertRaisesRegex(ValueError, "complete compiled selection"):
            support.recheck_runtime(environment, runtime, True)

    def test_runner_rejects_post_binding_test_elf_identity_change(self):
        frozen = support.freeze_artifacts(self.admit(self.messages()), self.root / "frozen")
        probe = self.target / "runtime-probe"
        probe.write_text("#!/usr/bin/python3\nraise SystemExit(0)\n")
        probe.chmod(0o700)
        inventory = self.root / "inventory.json"
        inventory.write_text(json.dumps({"rust-suites": {"codex-core": {"binary-path": str(probe), "testcases": {"case": {}}}}}))
        selection = {"inventory": str(inventory), "inventory_sha256": support.file_record(inventory)["sha256"], "selected_test_ids": [["codex-core", "case"]]}
        env, state = {}, {"support": frozen}
        with mock.patch.object(support.subprocess, "check_output", return_value="host: x86_64-unknown-linux-gnu\n"):
            support.bind_runtime(self.repo, env, state, selection, self.root, "default-codex-core")
        probe.write_text(probe.read_text() + "# later linking\n")
        result = subprocess.run([state["runtime"]["wrapper"]["path"], str(probe), "--exact", "case"], capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"executable identity changed", result.stderr)
        self.assertFalse(Path(state["runtime"]["audit"]).exists())

    def test_final_custody_rechecks_frozen_helpers_after_later_owners(self):
        source = self.root / "committed-source"
        source.mkdir()
        (source / "source.txt").write_text("fixed source for final custody control\n")
        for argv in (["init", "-q"], ["add", "source.txt"],
                     ["-c", "user.name=Core control", "-c", "user.email=core@example.invalid",
                      "commit", "-qm", "Control source"]):
            subprocess.run(["git", "-C", str(source), *argv], check=True,
                           capture_output=True, timeout=10)
        output = self.root / "custody"
        output.mkdir()
        run = SimpleNamespace(output=output, summary={})
        archived = {"status": "passed", "result": custody.archive_source(run, source)}
        frozen = support.freeze_artifacts(self.admit(self.messages()), self.root / "frozen")
        state = {"support": frozen}
        for key in ("zsh", "metadata", "wrapper", "audit"):
            path = self.root / ("retained-" + key)
            path.write_text("independent " + key + " control\n")
            if key == "zsh":
                state[key] = support.file_record(path)
            else:
                state.setdefault("runtime", {})[key] = str(path) if key == "audit" else support.file_record(path)
        support.retain_inputs(run, state)
        self.assertEqual(len(run.summary["formal_input_identities"]), 12)
        self.assertNotIn(state["runtime"]["audit"], run.summary["formal_input_identities"])
        support.retain_inputs(run, state, completed=True)
        self.assertEqual(len(run.summary["formal_input_identities"]), 13)
        self.assertTrue(custody.finish(run, source, archived, None)["all_retained_test_and_non_test_ELFs_verified"])
        retained = Path(frozen["binaries"]["test_stdio_server"]["path"])
        old = retained.read_bytes()
        retained.chmod(0o700)
        retained.write_bytes(old + b"later owner changed the retained helper")
        retained.chmod(0o500)
        with self.assertRaisesRegex(ValueError, "formal oracle or native evidence changed"):
            custody.finish(run, source, archived, None)
        with self.assertRaisesRegex(ValueError, "retained helper evidence changed"):
            support.retain_inputs(run, state, completed=True)


if __name__ == "__main__":
    unittest.main()
