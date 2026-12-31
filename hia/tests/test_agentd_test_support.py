import copy
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agentd_test_support as binding
from test_agentd_fixture_inputs import make_inputs, prepare_mocked


class ProcessBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="agentd-binding-unit-")
        self.root = Path(self.temp.name).resolve()

    def tearDown(self):
        self.temp.cleanup()

    def artifact_messages(self, profile, native):
        rows = []
        for package, relative in binding.UNITS.items():
            if package == "codex-utils-hia-native" and not native:
                continue
            target = {"name": "lib", "kind": ["lib"],
                      "src_path": str(self.root / "codex-rs" / relative / "src/lib.rs")}
            features = sorted(binding.expected_features(profile, native)) if package == binding.PACKAGE else (["hia-native"] if native else [])
            rows.append({"reason": "compiler-artifact",
                         "package_id": "path+file://" + str(self.root / "codex-rs" / relative) + "#" + package + "@0.0.0",
                         "manifest_path": str(self.root / "codex-rs" / relative / "Cargo.toml"),
                         "features": features, "target": target, "profile": {"test": False}})
            if package == binding.PACKAGE:
                binary = copy.deepcopy(rows[-1])
                binary["target"] = {"name": binding.PACKAGE, "kind": ["bin"],
                                    "src_path": str(self.root / "codex-rs/hepta-agentd/src/main.rs")}
                binary["executable"] = str(self.root / "target/debug" / binding.PACKAGE)
                binary["filenames"] = [binary["executable"]]
                rows.append(binary)
        return rows + [{"reason": "build-finished", "success": True}]

    def runtime(self):
        fixtures = self.root / "fixtures"
        fixtures.mkdir()
        binaries = {}
        for name in binding.SUPPORT:
            path = fixtures / name
            path.write_text("#!/usr/bin/python3\nprint(" + repr(name) + ")\n")
            path.chmod(0o755)
            binaries[name] = {**binding.file_record(path), "package_id": name,
                              "target": {"kind": ["bin"], "name": name},
                              "features": [], "profile": {"test": False}}
        state = {"support": binding.freeze_artifacts(
            {"binaries": binaries, "native": False, "consumer_profile": "production",
             "input_hashes": {}}, self.root / "frozen")}
        binary = fixtures / "test-probe"
        binary.write_text("""#!/usr/bin/python3
import json,os,pathlib,stat,subprocess,sys
if '--list' in sys.argv:
 print('probe: test')
 raise SystemExit(0)
root=pathlib.Path(os.environ['PROBE_ROOT'])
made=root/'created';made.mkdir()
file=made/'value';file.write_text('private')
explicit=root/'explicit';explicit.mkdir();explicit.chmod(0o775)
keys=['CARGO_BIN_EXE_codex-hepta-agentd','CARGO_BIN_EXE_codex_hepta_agentd','CARGO_BIN_EXE_codex','HEPTA_COGNITIVE_TEST_CODEX_EXE']
result={'bindings':{key:os.environ[key] for key in keys},
 'fixture_bindings':{key:os.environ[key] for key in ['HEPTA_CANONICAL_GENERATION_QUALIFICATION_INPUT','HEPTA_CANONICAL_GENERATION_QUALIFICATION_SHA256','HEPTA_TEST_SOCKET_TMPDIR']},
 'directory_mode':stat.S_IMODE(made.stat().st_mode),'file_mode':stat.S_IMODE(file.stat().st_mode),
 'explicit_mode':stat.S_IMODE(explicit.stat().st_mode),
 'agentd':subprocess.check_output([os.environ[keys[0]]],text=True).strip(),
 'codex':subprocess.check_output([os.environ[keys[3]]],text=True).strip()}
(root/'probe.json').write_text(json.dumps(result))
""")
        binary.chmod(0o755)
        output = self.root / "output"
        (output / "logs").mkdir(parents=True)
        prefix = "default-codex-hepta-agentd-production"
        inventory = output / "logs" / (prefix + "-selection.stdout")
        suite = "codex-hepta-agentd::binding_probe"
        inventory.write_text(json.dumps({"rust-suites": {suite: {"binary-path": str(binary)}}}))
        selection = {"inventory": str(inventory), "inventory_sha256": binding.file_record(inventory)["sha256"],
                     "profile": "production", "selected_test_ids": [[suite, "probe"]]}
        env = {key: value for key, value in os.environ.items()
               if not (key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER"))}
        env.pop("CARGO_BUILD_TARGET", None)
        env.update(PROBE_ROOT=str(self.root))
        repo, fixture_environment, fixture_output, doc = make_inputs(self.root / "canonical", self.root)
        env.update(fixture_environment)
        state["support"]["fixture_inputs"] = prepare_mocked(repo, env, output, doc)
        with patch.object(binding.subprocess, "check_output", return_value="host: x86_64-unknown-linux-gnu\n"):
            binding.bind_runtime(self.root, env, state, selection, output)
        return state, env, selection, output, prefix, binary

    def invoke(self, state, env, binary, case="probe"):
        child = dict(env)
        for key in ("CARGO_BIN_EXE_codex-hepta-agentd", "CARGO_BIN_EXE_codex_hepta_agentd",
                    "CARGO_BIN_EXE_codex", "HEPTA_COGNITIVE_TEST_CODEX_EXE",
                    binding.fixture_inputs.INPUT_ENV, binding.fixture_inputs.SHA_ENV,
                    binding.fixture_inputs.SOCKET_ENV):
            child[key] = "/unadmitted/nextest-override"
        return subprocess.run([state["runtime"]["wrapper"]["path"], str(binary),
                               "--exact", case, "--nocapture"], env=child,
                              capture_output=True, text=True, timeout=10)

    def prepared_profile(self, native, mutation=None, suffix=""):
        root = self.root / (("native" if native else "default") + suffix)
        target = root / "target"
        target.mkdir(parents=True)
        support_binary = target / binding.PACKAGE
        support_binary.write_bytes(b"source-built-agentd-process")
        support_binary.chmod(0o700)
        cargo_binary = target / "codex"
        cargo_binary.write_bytes(b"source-built-codex-process")
        cargo_binary.chmod(0o700)
        snapshot = root / "codex-snapshot"
        snapshot.write_bytes(cargo_binary.read_bytes())
        snapshot.chmod(0o500)
        features = ["hia-native"] if native else []
        artifact = {"reason": "compiler-artifact", "package_id": "codex-cli",
                    "target": {"kind": ["bin"], "name": "codex"},
                    "features": features, "profile": {"test": False},
                    "executable": str(cargo_binary)}
        cargo_log = root / "cargo.stdout"
        cargo_log.write_text(json.dumps(artifact) + "\n" +
                             json.dumps({"reason": "build-finished", "success": True}) + "\n")
        policy_log = root / "policy.stdout"
        policy_log.write_text(json.dumps({"schema": "policy-admission", "passed": True}) + "\n")
        record = binding.file_record(cargo_log)
        receipt = {"schema": "codex.hia.agentd-cli-fixture.v1", "package": "codex-cli",
                   "mode": "native" if native else "default", "features": features,
                   "cargo_executable": str(cargo_binary), "executable": str(snapshot),
                   "sha256": binding.file_record(snapshot)["sha256"],
                   "input_hashes": {str(path): binding.file_record(path)["sha256"]
                                    for path in (snapshot, cargo_log, policy_log)}}
        if native:
            receipt["native_policy"] = {"actual_cargo_log": {
                key: record[key] for key in ("path", "bytes", "sha256")}}
        if mutation is not None:
            mutation(receipt, cargo_log, policy_log, artifact)
        cli = {"status": "passed", "result": receipt,
               "stdout": str(policy_log if native else cargo_log)}
        admitted_support = {"native": native, "consumer_profile": "production",
                            "input_hashes": {},
                            "binaries": {binding.PACKAGE: binding.file_record(support_binary)}}
        output = root / "output"
        output.mkdir()

        class Run:
            def __init__(self):
                self.output = output
                self.stages = []

            def stage(self, name, command=None, **kwargs):
                row = {"name": name, "status": "passed"}
                if any(item["status"] != "passed" for item in kwargs.get("depends", ())):
                    row["status"] = "blocked"
                elif name.endswith("-support-build"):
                    row["result"] = admitted_support
                else:
                    try:
                        row["result"] = kwargs["check"](row)
                    except (KeyError, ValueError) as error:
                        row.update(status="failed", error=str(error))
                self.stages.append(row)
                return row

        run = Run()
        with patch.object(binding, "bind_runtime", return_value=None), \
             patch.object(binding.fixture_inputs, "prepare", return_value={}), \
             patch.object(binding.fixture_inputs, "recheck", return_value={}):
            _, _, state = binding.prepare_profile(run, root, native, "production",
                {"CARGO_TARGET_DIR": str(target)}, (), cli, {"profile": "production"})
        return run, state, cli, cargo_log

    def test_native_policy_stage_freezes_from_bound_cargo_log(self):
        run, state, cli, cargo_log = self.prepared_profile(True)
        self.assertEqual(state["admitted"]["status"], "passed", run.stages)
        self.assertNotEqual(cli["stdout"], str(cargo_log))
        original = Path(cli["result"]["cargo_executable"])
        frozen = Path(state["support"]["binaries"]["codex"]["path"])
        self.assertEqual(frozen.read_bytes(), original.read_bytes())
        self.assertNotEqual(frozen.stat().st_ino, original.stat().st_ino)
        self.assertEqual(stat.S_IMODE(frozen.stat().st_mode), 0o500)
        self.assertEqual(state["support"]["cargo_binaries"]["codex"]["path"], str(original))

    def test_default_stage_keeps_its_direct_cargo_log(self):
        run, state, cli, cargo_log = self.prepared_profile(False)
        self.assertEqual(state["admitted"]["status"], "passed", run.stages)
        self.assertEqual(cli["stdout"], str(cargo_log))
        self.assertNotIn("native_policy", cli["result"])
        self.assertEqual(state["support"]["binaries"]["codex"]["features"], [])

    def test_native_bound_cargo_log_tampering_fails_before_cli_freeze(self):
        for field in ("bytes", "sha256", "input_hash"):
            def mutate(receipt, cargo_log, policy_log, artifact):
                if field == "input_hash":
                    receipt["input_hashes"].pop(str(cargo_log))
                elif field == "bytes":
                    receipt["native_policy"]["actual_cargo_log"][field] += 1
                else:
                    receipt["native_policy"]["actual_cargo_log"][field] = "0" * 64
            with self.subTest(field=field):
                run, state, _, _ = self.prepared_profile(True, mutate, "-" + field)
                self.assertEqual(state["admitted"]["status"], "blocked")
                self.assertEqual(run.stages[1]["status"], "failed")
                self.assertIn("Cargo log differs from its policy receipt", run.stages[1]["error"])
                self.assertNotIn("codex", state["support"]["binaries"])

    def test_native_cargo_artifact_checks_still_reject_policy_and_duplicate_logs(self):
        for kind in ("policy", "duplicate"):
            def mutate(receipt, cargo_log, policy_log, artifact):
                if kind == "policy":
                    path = policy_log
                else:
                    path = cargo_log
                    path.write_text(json.dumps(artifact) + "\n" + json.dumps(artifact) + "\n")
                record = binding.file_record(path)
                receipt["input_hashes"][str(path)] = record["sha256"]
                receipt["native_policy"]["actual_cargo_log"] = {
                    key: record[key] for key in ("path", "bytes", "sha256")}
            with self.subTest(kind=kind):
                run, state, _, _ = self.prepared_profile(True, mutate, "-" + kind)
                self.assertEqual(state["admitted"]["status"], "blocked")
                self.assertIn("lacks its actual Cargo artifact", run.stages[1]["error"])
                self.assertNotIn("codex", state["support"]["binaries"])

    def test_exact_six_profile_feature_routes(self):
        for native in (False, True):
            for profile in ("production", "read-only", "qualification"):
                with self.subTest(native=native, profile=profile):
                    units, artifact = binding.artifact_inventory(
                        self.root, profile, native, self.artifact_messages(profile, native))
                    self.assertEqual(set(artifact["features"]), binding.expected_features(profile, native))
                    self.assertEqual(bool(units["codex-utils-hia-native"]), native)
                    self.assertIn("--locked", binding.build_command(profile, native))
                    self.assertEqual("--no-default-features" in binding.build_command(profile, native),
                                     profile == "read-only")

    def test_foreign_profile_dependency_and_target_are_rejected(self):
        mutations = []
        rows = self.artifact_messages("production", True)
        wrong = copy.deepcopy(rows); wrong[0]["features"].append("qualification-cognitive-write")
        mutations.append(wrong)
        wrong = copy.deepcopy(rows); wrong[0]["profile"]["test"] = True
        mutations.append(wrong)
        wrong = copy.deepcopy(rows)
        for row in wrong:
            if row.get("manifest_path", "").endswith("hepta-neuron/Cargo.toml"):
                row["features"] = []
        mutations.append(wrong)
        wrong = copy.deepcopy(rows)
        for row in wrong:
            if row.get("manifest_path", "").endswith("hepta-learning-ledger/Cargo.toml"):
                row["features"].append("qualification-legacy-write")
        mutations.append(wrong)
        wrong = copy.deepcopy(rows); wrong[0]["target"]["src_path"] = "/foreign/src/lib.rs"
        mutations.append(wrong)
        wrong = copy.deepcopy(rows)
        wrong = [row for row in wrong if not row.get("manifest_path", "").endswith("hepta-memory/Cargo.toml")]
        mutations.append(wrong)
        for index, messages in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ValueError):
                binding.artifact_inventory(self.root, "production", True, messages)

    def test_real_child_overrides_nextest_bindings_and_private_creation_only(self):
        state, env, selection, output, prefix, binary = self.runtime()
        result = self.invoke(state, env, binary)
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = json.loads((self.root / "probe.json").read_text())
        self.assertEqual(observed["agentd"], binding.PACKAGE)
        self.assertEqual(observed["codex"], "codex")
        self.assertEqual(observed["directory_mode"], 0o700)
        self.assertEqual(observed["file_mode"], 0o600)
        self.assertEqual(observed["explicit_mode"], 0o775)
        self.assertEqual(observed["fixture_bindings"], state["support"]["fixture_inputs"]["environment"])
        self.assertEqual(observed["bindings"]["CARGO_BIN_EXE_codex-hepta-agentd"],
                         state["support"]["binaries"][binding.PACKAGE]["path"])
        post = binding.recheck_support(state, env, True)
        self.assertEqual(post["runtime"]["actual_bound_tests"], 1)
        transport = self.root / "transport"
        shutil.copytree(output, transport)
        (self.root / "fixtures").rename(self.root / "retired-fixtures")
        (self.root / "frozen").rename(self.root / "retired-frozen")
        replay = binding.replay_runtime(transport, prefix, selection, state["support"], post)
        self.assertEqual(replay, {"actual_bound_tests": 1, "frozen_helpers": 2})
        audit = transport / "reports" / (prefix + "-runtime.jsonl")
        row = json.loads(audit.read_text()); row["case"] = "foreign"
        audit.write_text(json.dumps(row) + "\n")
        with self.assertRaises(ValueError):
            binding.replay_runtime(transport, prefix, selection, state["support"], post)

    def test_unselected_invocation_and_changed_helper_fail_before_execution(self):
        state, env, selection, output, prefix, binary = self.runtime()
        result = self.invoke(state, env, binary, "foreign")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "probe.json").exists())
        self.assertFalse(Path(state["runtime"]["audit"]).exists())
        helper = Path(state["support"]["binaries"][binding.PACKAGE]["path"])
        helper.chmod(0o700)
        helper.write_text("#!/usr/bin/python3\nprint('changed')\n")
        helper.chmod(0o500)
        result = self.invoke(state, env, binary)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "probe.json").exists())
        with self.assertRaises(ValueError):
            binding.recheck_support(state, env)

    def test_metadata_and_runner_rebinding_fail_closed(self):
        state, env, selection, output, prefix, binary = self.runtime()
        alternate = dict(env); alternate[state["runtime"]["runner_key"]] = "/foreign/runner"
        with self.assertRaises(ValueError):
            binding.recheck_support(state, alternate)
        metadata = Path(state["runtime"]["metadata"]["path"])
        metadata.chmod(0o600)
        data = json.loads(metadata.read_text()); data["creation_mask"] = 0
        metadata.write_text(json.dumps(data))
        metadata.chmod(0o400)
        result = self.invoke(state, env, binary)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "probe.json").exists())

    def test_changed_frozen_fixture_fails_before_test_execution(self):
        state, env, selection, output, prefix, binary = self.runtime()
        fixture = Path(state["support"]["fixture_inputs"]["files"]["python"]["path"])
        fixture.chmod(0o700)
        fixture.write_bytes(b"changed fixture executable")
        fixture.chmod(0o500)
        result = self.invoke(state, env, binary)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "probe.json").exists())
        self.assertFalse(Path(state["runtime"]["audit"]).exists())
        with self.assertRaises(ValueError):
            binding.recheck_support(state, env)


if __name__ == "__main__":
    unittest.main(verbosity=2)
