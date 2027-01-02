"""Check complete Cargo forwarding routes and real runtime fault-fixture isolation."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from consumer_manifest import select_consumers
from runtime_test_support import (CLI_ENVIRONMENT, admit_codex_cli, bind_codex_cli,
                                  codex_cli_command, prepare_codex_cli, prepare_runtime_support)

SPEC = importlib.util.spec_from_file_location("hia_validation", Path(__file__).resolve().parents[1] / "validate.py")
validate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate)


class ConsumerRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-route-test-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.workspace = self.repo / "codex-rs"
        self.workspace.mkdir()
        self.bridge = {"package": "codex-bridge", "path": "codex-rs/bridge"}
        self.domain = {"package": "codex-domain", "path": "codex-rs/domain"}
        self.upper = {"package": "codex-upper", "path": "codex-rs/upper", "via": [self.domain]}
        self.row = {"module": "alpha", "production_link_sites": ["codex-rs/bridge/build.rs"],
                    "consumer_packages": [self.domain, self.upper]}
        self.files = {
            "bridge": '[package]\nname="codex-bridge"\n[features]\nhia-native=[]\nalpha=["hia-native"]\n',
            "domain": '[package]\nname="codex-domain"\n[features]\n'
                      'hia-native=["dep:codex-bridge", "codex-bridge/alpha"]\n'
                      '[dependencies]\ncodex-bridge={ workspace=true, optional=true }\n',
            "upper": '[package]\nname="codex-upper"\n[features]\n'
                     'hia-native=["codex-domain/hia-native"]\n'
                     '[dependencies]\ncodex-domain={ workspace=true }\n'}
        for name, content in self.files.items():
            root = self.workspace / name
            root.mkdir()
            (root / "Cargo.toml").write_text(content)
        (self.workspace / "Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-bridge={path="bridge"}\ncodex-domain={path="domain"}\n')
        (self.workspace / "bridge/build.rs").write_text(
            'if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() { link_native("alpha"); }\n')

    def select(self):
        return select_consumers(self.repo, [self.row], {"codex-bridge": self.bridge})

    def test_actual_upper_route_selects_both_product_owners(self):
        self.assertEqual(self.select(), [
            {"package": "codex-domain", "path": "codex-rs/domain", "modules": ["alpha"]},
            {"package": "codex-upper", "path": "codex-rs/upper", "modules": ["alpha"]}])

    def test_each_feature_edge_must_forward_to_the_next_package(self):
        for name, old, new in (
                ("upper", '"codex-domain/hia-native"', '"codex-domain?/hia-native"'),
                ("upper", '"codex-domain/hia-native"', ""),
                ("domain", ', "codex-bridge/alpha"', ""),
                ("domain", '"dep:codex-bridge", ', "")):
            with self.subTest(package=name, new=new):
                path = self.workspace / name / "Cargo.toml"
                path.write_text(self.files[name].replace(old, new))
                with self.assertRaises(ValueError):
                    self.select()
                path.write_text(self.files[name])

    def test_optional_intermediate_requires_activation_and_preserves_feature_aliases(self):
        path = self.workspace / "upper/Cargo.toml"
        content = self.files["upper"].replace('workspace=true', 'workspace=true, optional=true')
        path.write_text(content)
        with self.assertRaisesRegex(ValueError, "activate"):
            self.select()
        path.write_text(content.replace('hia-native=["codex-domain/hia-native"]',
            'hia-native=["enable-native"]\nenable-native=["dep:codex-domain", "codex-domain/hia-native"]'))
        self.assertEqual(len(self.select()), 2)

    def test_workspace_dependency_path_and_package_identity_are_checked(self):
        path = self.workspace / "Cargo.toml"
        original = path.read_text()
        for broken in (original.replace('path="domain"', 'path="upper"'),
                       original.replace('path="domain"', 'path="domain", package="codex-upper"')):
            with self.subTest(value=broken):
                path.write_text(broken)
                with self.assertRaisesRegex(ValueError, "dependency path"):
                    self.select()
        path.write_text(original)

    def test_cycles_missing_hops_and_path_aliases_are_rejected(self):
        for via in ([self.domain, self.upper], [self.domain, self.domain], [],
                    [{"package": "codex-domain", "path": "codex-rs/upper/../domain"}]):
            with self.subTest(via=via):
                self.upper["via"] = via
                with self.assertRaises(ValueError):
                    self.select()
        self.upper["via"] = [self.domain]

    def test_final_native_link_guard_and_optional_bridge_remain_required(self):
        build = self.workspace / "bridge/build.rs"
        original = build.read_text()
        build.write_text(original.replace("CARGO_FEATURE_ALPHA", "CARGO_FEATURE_OTHER"))
        with self.assertRaisesRegex(ValueError, "declared domain feature"):
            self.select()
        build.write_text(original)
        path = self.workspace / "domain/Cargo.toml"
        path.write_text(self.files["domain"].replace("optional=true", "optional=false"))
        with self.assertRaisesRegex(ValueError, "optional"):
            self.select()


class SupportingNativeConsumerTests(unittest.TestCase):
    """Exercise routing and result admission; these fixtures do not execute Rust."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-native-support-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = self.root / "nextest.toml"
        self.config.write_text('[store]\ndir=' + json.dumps(str(self.root / "junit")) + '\n')
        self.junit = self.root / "junit/local/junit.xml"
        self.junit.parent.mkdir(parents=True)
        self.ids = [["codex-core", "first"], ["codex-core", "second"]]

    def invoke(self, label, body, *, compiled="passed", policy="passed", returncode=0):
        output = self.root / label
        output.mkdir()
        run = validate.Run(output)
        inventory = output / "inventory.json"
        inventory.write_text(json.dumps(self.ids))
        custody = validate.qualification.C
        captured = {"name": "native-codex-core-complete-support-compiled-custody",
                    "status": compiled,
                    "result": {"inventory": custody.identity(inventory),
                               "configuration": custody.identity(self.config),
                               "compiled_test_ids": self.ids, "preserved": {}}}
        prior = b"prior attempt JUnit must never qualify the new command"
        self.junit.write_bytes(prior)
        calls = []
        def command(argv, **kwargs):
            calls.append((argv, kwargs))
            self.assertFalse(self.junit.exists())
            self.junit.write_text(body)
            kwargs["stderr"].write(b"2 passed, 0 skipped\n")
            return SimpleNamespace(returncode=returncode)
        environment = {"CARGO_TARGET_DIR": "wrong-default", "CODEX_HIA_NATIVE_LIB_DIR": "/native-fixture"}
        dependencies = ({"name": "policy-admission", "status": policy},)
        with patch.object(validate.qualification, "capture_stage", return_value=captured) as capture, \
             patch.object(validate.core_test_support, "prepare_support",
                          side_effect=lambda run, repo, native, config, env, deps, **kwargs: (dict(env), deps, {})), \
             patch.object(validate.core_test_support, "admit_runtime", return_value={"fixture_only": True}), \
             patch.object(validate.core_test_support, "recheck", return_value={"fixture_only": True}), \
             patch.object(validate.core_workspace, "prepare_runtime",
                          side_effect=lambda run, repo, native, cfg, env, deps, captured, name:
                          ({}, (*deps, captured), captured)), \
             patch.object(validate.core_workspace, "recheck", return_value={"fixture_only": True}), \
             patch.object(custody, "verify_preserved", return_value={"fixture_only": True}), \
             patch.object(validate.subprocess, "run", side_effect=command):
            result = validate.qualification.additional_native_packages(
                run, self.root, self.config, environment, dependencies,
                validate.owner_command, validate.junit_result)
        self.assertEqual(capture.call_args.args[2:5], ("codex-core", True, self.config))
        self.assertEqual(capture.call_args.args[5]["CARGO_TARGET_DIR"], run.summary["cargo_targets"]["native"])
        self.assertEqual(environment["CARGO_TARGET_DIR"], "wrong-default")
        self.assertEqual((output / "reports/native-codex-core-complete-support-previous.xml").read_bytes(), prior)
        for argv, kwargs in calls:
            self.assertEqual(argv[:4], ["just", "test", "-p", "codex-core"])
            for flag, value in (("--features", "codex-core/hia-native"), ("--run-ignored", "all"),
                                ("--no-tests", "fail"), ("--retries", "0"), ("--test-threads", "2")):
                self.assertEqual(argv[argv.index(flag) + 1], value)
            self.assertEqual(kwargs["env"]["CARGO_TARGET_DIR"], run.summary["cargo_targets"]["native"])
            self.assertEqual(kwargs["env"]["CODEX_HIA_NATIVE_LIB_DIR"], "/native-fixture")
        return result[0], calls

    def xml(self, cases):
        return '<testsuites><testsuite tests="' + str(len(cases)) + '">' + ''.join(cases) + '</testsuite></testsuites>'

    def test_native_command_requires_full_compiled_identity_union(self):
        cases = ['<testcase classname="codex-core" name="first"/>',
                 '<testcase classname="codex-core" name="second"/>']
        result, calls = self.invoke("complete", self.xml(cases))
        self.assertEqual(result["status"], "passed")
        self.assertEqual(len(calls), 1)
        for name, changed in (("missing", cases[:1]), ("duplicate", [cases[0], cases[0]]),
                              ("unknown", [cases[0], cases[1].replace("second", "other")]),
                              ("skipped", [cases[0], '<testcase classname="codex-core" name="second"><skipped/></testcase>']),
                              ("failed", [cases[0], '<testcase classname="codex-core" name="second"><failure/></testcase>'])):
            with self.subTest(name=name):
                rejected, calls = self.invoke(name, self.xml(changed))
                self.assertEqual(rejected["status"], "failed")
                self.assertEqual(len(calls), 1)
        rejected, _ = self.invoke("exit-failure", self.xml(cases), returncode=1)
        self.assertEqual(rejected["status"], "failed")

    def test_failed_compilation_or_native_policy_blocks_execution(self):
        for label, compiled, policy in (("compile", "failed", "passed"),
                                         ("policy", "passed", "failed")):
            with self.subTest(label=label):
                result, calls = self.invoke(label, "unused", compiled=compiled, policy=policy)
                self.assertEqual(result["status"], "blocked")
                self.assertFalse(calls)

    def test_sdk_cannot_be_sent_to_a_nonexistent_native_feature(self):
        output = self.root / "sdk"
        output.mkdir()
        run = validate.Run(output)
        with patch.object(validate.qualification, "capture_stage") as capture, \
             self.assertRaisesRegex(ValueError, "unknown additional native owner"):
            validate.qualification.additional_native_packages(
                run, self.root, self.config, {}, (), validate.owner_command,
                validate.junit_result, packages=("codex-extension-api",))
        capture.assert_not_called()


class CodexCliFixtureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-cli-fixture-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        manifest = self.repo / "codex-rs/cli/Cargo.toml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('[package]\nname="codex-cli"\n[[bin]]\nname="codex"\n'
                            '[features]\nhia-native=[]\n')
        server_manifest = self.repo / "codex-rs/app-server/Cargo.toml"
        server_manifest.parent.mkdir()
        server_manifest.write_text('[package]\nname="codex-app-server"\n'
                                   '[features]\ndefault=[]\nhia-native=[]\n')
        (self.repo / "codex-rs/Cargo.lock").write_text("# locked fixture inputs\n")
        self.target = self.root / "target"
        self.target.mkdir()
        self.binary = self.target / "codex"
        self.binary.write_text("#!/bin/sh\nexit 0\n")
        self.binary.chmod(0o755)
        self.log = self.root / "cargo.jsonl"
        self.snapshot = self.root / "snapshot/codex"
        self.artifact = {"reason": "compiler-artifact", "manifest_path": str(manifest),
                         "target": {"name": "codex", "kind": ["bin"]},
                         "profile": {"test": False}, "features": [], "fresh": False,
                         "executable": str(self.binary), "filenames": [str(self.binary)]}
        self.server_artifact = {"reason": "compiler-artifact", "manifest_path": str(server_manifest),
                                "target": {"name": "codex_app_server", "kind": ["lib"]},
                                "profile": {"test": False}, "features": ["default"], "fresh": False}

    def write_log(self, artifact=None, finished=True, duplicate=False, server_artifacts=None):
        rows = [self.artifact if artifact is None else artifact]
        if duplicate:
            rows += rows
        if server_artifacts is None:
            features = ["default"] + (["hia-native"] if "hia-native" in rows[0]["features"] else [])
            server_artifacts = [{**self.server_artifact, "features": features}]
        rows += server_artifacts
        rows.append({"reason": "build-finished", "success": finished})
        self.log.write_text("".join(json.dumps(row) + "\n" for row in rows))

    def bind(self, native=False):
        return bind_codex_cli(self.repo, self.log, self.target, native, self.snapshot)

    def test_actual_artifact_snapshot_survives_target_rebuild_and_rechecks_inputs(self):
        self.write_log()
        receipt = self.bind()
        self.binary.write_text("a later Cargo feature mode replaced this path\n")
        self.assertTrue(admit_codex_cli(receipt, False)["unchanged"])
        for path in receipt["input_hashes"]:
            with self.subTest(input=path):
                bound = Path(path)
                original = bound.read_bytes()
                bound.write_bytes(original + b"changed")
                with self.assertRaisesRegex(ValueError, "inputs changed"):
                    admit_codex_cli(receipt, False)
                bound.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "unbound"):
            admit_codex_cli(receipt, True)

    def test_cli_feature_mode_is_forwarded_and_attested_by_cargo_artifact(self):
        self.assertNotIn("--features", codex_cli_command(False))
        self.assertEqual(codex_cli_command(True)[-2:], ["--features", "codex-cli/hia-native"])
        self.write_log()
        with self.assertRaisesRegex(ValueError, "feature mode"):
            self.bind(True)
        self.artifact["features"] = ["hia-native"]
        self.write_log()
        with self.assertRaisesRegex(ValueError, "feature mode"):
            self.bind(False)
        receipt = self.bind(True)
        self.assertTrue(admit_codex_cli(receipt, True)["unchanged"])

    def test_cli_native_feature_requires_the_actual_app_server_library_feature(self):
        self.artifact["features"] = ["hia-native"]
        native = {**self.server_artifact, "features": ["default", "hia-native"]}
        variants = [[], [native, native], [self.server_artifact],
                    [{**native, "features": ["hia-native", "hia-native"]}],
                    [{**native, "profile": {"test": True}}],
                    [{**native, "target": {"name": "codex_app_server", "kind": ["bin"]}}],
                    [{**native, "manifest_path": str(self.root / "foreign/Cargo.toml")}]]
        for index, rows in enumerate(variants):
            with self.subTest(artifacts=rows):
                self.snapshot = self.root / f"snapshot-{index}" / "codex"
                self.write_log(server_artifacts=rows)
                with self.assertRaisesRegex(ValueError, "AppServer"):
                    self.bind(True)
                self.assertFalse(self.snapshot.exists())

    def test_default_cli_cannot_be_bound_to_a_native_app_server_library(self):
        native = {**self.server_artifact, "features": ["default", "hia-native"]}
        self.write_log(server_artifacts=[native])
        with self.assertRaisesRegex(ValueError, "AppServer"):
            self.bind(False)

    def test_wrong_missing_nonexecutable_or_duplicate_artifact_cannot_be_admitted(self):
        foreign = self.root / "foreign-codex"
        foreign.write_bytes(self.binary.read_bytes())
        foreign.chmod(0o755)
        variants = [
            {"manifest_path": str(self.root / "other/Cargo.toml")},
            {"target": {"name": "hepta", "kind": ["bin"]}},
            {"profile": {"test": True}},
            {"executable": None},
            {"executable": str(foreign), "filenames": [str(foreign)]},
            {"filenames": []},
        ]
        for changes in variants:
            with self.subTest(changes=changes):
                self.write_log({**self.artifact, **changes})
                with self.assertRaises(ValueError):
                    self.bind()
                self.assertFalse(self.snapshot.exists())
        self.write_log(duplicate=True)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.bind()
        self.write_log(finished=False)
        with self.assertRaisesRegex(ValueError, "did not finish"):
            self.bind()
        self.write_log()
        self.binary.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "executable"):
            self.bind()

    def test_failed_build_clears_inherited_executable_and_keeps_dependency_failed(self):
        tools = self.root / "bin"
        tools.mkdir()
        cargo = tools / "cargo"
        cargo.write_text("#!" + sys.executable + "\nimport os, sys\n"
                         "assert 'HEPTA_COGNITIVE_TEST_CODEX_EXE' not in os.environ\n"
                         "raise SystemExit(27)\n")
        cargo.chmod(0o755)
        output = self.root / "evidence"
        output.mkdir()
        run = validate.Run(output)
        environment = {**os.environ, "PATH": str(tools) + os.pathsep + os.environ["PATH"],
                       "CARGO_TARGET_DIR": str(self.target), CLI_ENVIRONMENT: str(self.binary)}
        env, stage = prepare_codex_cli(run, self.repo, False, environment, ())
        self.assertEqual((stage["status"], stage["returncode"]), ("failed", 27))
        self.assertNotIn(CLI_ENVIRONMENT, env)
        self.assertEqual(environment[CLI_ENVIRONMENT], str(self.binary))
        dependent = run.stage("agentd-tests", [sys.executable, "-c", "raise SystemExit(99)"],
                              cwd=self.repo, depends=(stage,))
        independent = run.stage("independent-owner", [sys.executable, "-c", "pass"], cwd=self.repo)
        self.assertEqual((dependent["status"], independent["status"]), ("blocked", "passed"))
        self.assertFalse((output / "agentd-codex/default/codex").exists())

    def native_policy_tools(self, tools):
        """Synthetic subprocess protocols test wiring; they do not qualify Rust."""
        hia = self.repo / "hia"
        hia.mkdir()
        source = Path(__file__).resolve().parents[1] / "runtime_test_support.py"
        (hia / "runtime_test_support.py").write_bytes(source.read_bytes())
        self.sysroot = self.root / "actual-toolchain"
        (self.sysroot / "bin").mkdir(parents=True)
        self.actual_rustc = self.sysroot / "bin/rustc"
        self.actual_rustc.write_text("#!" + sys.executable + "\n# actual fixture compiler\n"
                                   "print(" + repr(str(self.sysroot)) + ")\n")
        self.actual_rustc.chmod(0o755)
        self.rustup_shim = tools / "rustc"
        self.rustup_shim.write_text("#!" + sys.executable + "\nimport sys\n"
                                   "assert sys.argv[1:] == ['--print', 'sysroot']\n"
                                   "print(" + repr(str(self.sysroot)) + ")\n")
        self.rustup_shim.chmod(0o755)
        (hia / "prepare_unified_diff_policy.py").write_text(r'''
import argparse, hashlib, json, os
from pathlib import Path
def binding(path):
    p=Path(path).resolve(strict=True)
    return {"path":str(p),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
p=argparse.ArgumentParser()
for name in ("repo","rustc","config","receipt-root","bind-input","report"):
    p.add_argument("--"+name,required=True)
a=p.parse_args()
if os.environ.get("FAIL_NATIVE_CONFIG") == "1": raise SystemExit(67)
assert Path(a.rustc).name == "rustc" and Path(a.rustc).parent.name == "bin"
assert "actual-toolchain" in a.rustc and "RUSTC_WRAPPER" not in os.environ
assert os.environ["RUSTC"] == a.rustc
config=Path(a.config);config.parent.mkdir(parents=True,exist_ok=True)
value={"rustc":a.rustc,"receipt_root":a.receipt_root}
raw=json.dumps(value)
if config.exists(): assert config.read_text() == raw
else: config.write_text(raw)
report={"schema":"codex.hia.unified-policy-configuration.v1","passed":True,
        "actual_compiler_artifacts_qualified":False,
        "compiler":binding(a.rustc),"config":binding(config),"receipt_root":a.receipt_root,
        "supported_modes":[0,1],"mixed_policy_qualified":False,"lto_qualified":False,
        "source_inputs":[binding(a.bind_input),binding(Path(a.repo)/"hia/prepare_unified_diff_policy.py"),
                         binding(Path(a.repo)/"hia/similar_policy.py")],
        "environment":{"RUSTC_WRAPPER":str(Path(a.repo)/"hia/similar_policy.py"),
                       "CODEX_HIA_SIMILAR_POLICY_CONFIG":str(config)}}
out=Path(a.report);out.parent.mkdir(parents=True,exist_ok=True)
with out.open("x") as f:json.dump(report,f)
with Path(os.environ["NATIVE_POLICY_TRACE"]).open("a") as f:
    f.write(json.dumps({"stage":"configure","rustc":a.rustc,"config":a.config})+"\n")
''')
        (hia / "similar_policy.py").write_text(r'''
import hashlib,json,os,sys
from pathlib import Path
def binding(path):
    p=Path(path).resolve(strict=True)
    return {"path":str(p),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
assert sys.argv[1] == "--verify-cargo-log" and len(sys.argv)==3
if os.environ.get("FAIL_NATIVE_POLICY") == "1": raise SystemExit(74)
log=Path(sys.argv[2]);rows=[json.loads(x) for x in log.read_text().splitlines()]
assert rows[-1] == {"reason":"build-finished","success":True}
assert rows[0]["features"] == ["hia-native"]
config=json.loads(Path(os.environ["CODEX_HIA_SIMILAR_POLICY_CONFIG"]).read_text())
assert config["rustc"] == os.environ["RUSTC"]
target=Path(os.environ["CARGO_TARGET_DIR"])
report={"schema":"codex.hia.similar-policy-cache-admission.v1","passed":True,
        "cargo_log":binding(log),"consumer_artifacts":[{
         "actual_cargo_artifact":binding(target/"libcodex_apply_patch_fixture.rlib"),
         "selected_extern":binding(target/"libsimilar_fixture.rlib"),"policy_mode":0,
         "cargo_fresh":False,"cargo_package_id":"fixture","cargo_profile":{"test":False}}]}
if os.environ.get("BAD_NATIVE_POLICY") == "mode": report["consumer_artifacts"][0]["policy_mode"]=2
if os.environ.get("BAD_NATIVE_POLICY") == "log": report["cargo_log"]["sha256"]="0"*64
with Path(os.environ["NATIVE_POLICY_TRACE"]).open("a") as f:
    f.write(json.dumps({"stage":"verify","cargo_log":str(log),"rustc":config["rustc"]})+"\n")
print(json.dumps(report))
''')

    def native_cli(self, environment_changes=None, consumer="agentd"):
        run, env, _ = self.worker_runner()
        env["CARGO_TARGET_DIR"] = run.summary["cargo_targets"]["native"]
        if environment_changes:
            env.update(environment_changes)
        prepared, stage = prepare_codex_cli(run, self.repo, True, env, (), consumer=consumer)
        return run, env, prepared, stage

    def test_native_cli_uses_actual_sysroot_configurator_and_cargo_log_admission(self):
        run, original, env, stage = self.native_cli({
            "RUSTC_WRAPPER": "/unrecorded/wrapper", "RUSTC_WORKSPACE_WRAPPER": "/unrecorded/workspace",
            CLI_ENVIRONMENT: "/unrecorded/codex"})
        self.assertEqual(stage["status"], "passed", run.summary)
        self.assertEqual(stage["name"], "native-agentd-codex-policy-admission")
        self.assertEqual(env["RUSTC"], str(self.actual_rustc))
        self.assertNotEqual(env["RUSTC"], str(self.rustup_shim))
        self.assertNotIn("RUSTC_WORKSPACE_WRAPPER", env)
        trace = [json.loads(line) for line in Path(env["NATIVE_POLICY_TRACE"]).read_text().splitlines()]
        self.assertEqual([row["stage"] for row in trace], ["configure", "refresh", "verify"])
        built = next(row for row in run.summary["stages"] if row["name"] == "native-agentd-codex-build")
        self.assertEqual(built["command"], codex_cli_command(True))
        self.assertEqual(trace[-1]["cargo_log"], built["stdout"])
        self.assertEqual(original[CLI_ENVIRONMENT], "/unrecorded/codex")
        self.assertTrue(stage["result"]["native_policy"]["passed"])
        self.assertTrue(admit_codex_cli(stage["result"], True)["unchanged"])
        self.assertEqual(run.finish(), 0)

    def test_native_cli_refreshes_warm_defining_artifact_for_fresh_receipts(self):
        run, env, _ = self.worker_runner()
        target = Path(run.summary["cargo_targets"]["native"])
        target.mkdir(parents=True, exist_ok=True)
        defining = target / "libsimilar_fixture.rlib"
        defining.write_bytes(b"cached before the policy wrapper was configured")
        env["CARGO_TARGET_DIR"] = str(target)
        prepared, stage = prepare_codex_cli(run, self.repo, True, env, ())
        self.assertEqual(stage["status"], "passed", run.summary)
        trace = [json.loads(row) for row in Path(env["NATIVE_POLICY_TRACE"]).read_text().splitlines()]
        self.assertEqual(trace[1], {"stage": "refresh", "target": str(target),
                                   "removed_cached_artifact": True})
        self.assertEqual(defining.read_bytes(), b"actual fixture defining artifact")
        self.assertTrue(admit_codex_cli(stage["result"], True)["unchanged"])
        self.assertEqual(prepared[CLI_ENVIRONMENT], stage["result"]["executable"])
        self.assertEqual(run.finish(), 0)

    def test_failed_native_refresh_blocks_cli_and_dependent_owner(self):
        run, _, env, stage = self.native_cli({"FAIL_NATIVE_REFRESH": "1"})
        self.assertEqual([(row["status"], row.get("returncode")) for row in run.summary["stages"]],
                         [("passed", 0), ("passed", 0), ("failed", 71),
                          ("blocked", None), ("blocked", None)])
        self.assertNotIn(CLI_ENVIRONMENT, env)
        self.assertFalse((run.output / "agentd-codex/native/codex").exists())
        dependent = run.stage("agentd-tests", [sys.executable, "-c", "raise SystemExit(99)"],
                              cwd=self.repo, depends=(stage,))
        self.assertEqual(dependent["status"], "blocked")
        self.assertEqual(run.finish(), 1)

    def test_default_cli_preserves_warm_native_policy_cache(self):
        run, env, _ = self.worker_runner()
        target = Path(run.summary["cargo_targets"]["default"])
        target.mkdir(parents=True, exist_ok=True)
        defining = target / "libsimilar_fixture.rlib"
        original = b"existing default artifact must remain untouched"
        defining.write_bytes(original)
        env["CARGO_TARGET_DIR"] = str(target)
        _, stage = prepare_codex_cli(run, self.repo, False, env, ())
        self.assertEqual(stage["status"], "passed", run.summary)
        self.assertEqual(defining.read_bytes(), original)
        self.assertFalse(Path(env["NATIVE_POLICY_TRACE"]).exists())
        self.assertEqual(run.finish(), 0)

    def test_native_cli_rebuilds_cached_defining_crate_before_owner_compile(self):
        run, environment, _ = self.worker_runner()
        target = Path(run.summary["cargo_targets"]["native"])
        target.mkdir(parents=True, exist_ok=True)
        (target / "libsimilar_fixture.rlib").write_bytes(b"previous owner policy artifact")
        environment["CARGO_TARGET_DIR"] = str(target)
        env, stage = prepare_codex_cli(run, self.repo, True, environment, ())
        self.assertEqual(stage["status"], "passed", run.summary)
        refreshed = next(row for row in run.summary["stages"]
                         if row["name"] == "native-agentd-codex-policy-defining-crate-refresh")
        self.assertEqual(refreshed["command"],
                         ["cargo", "clean", "--locked", "-p", "similar", "--target-dir", str(target)])
        self.assertTrue(admit_codex_cli(stage["result"], True)["unchanged"])
        trace = [json.loads(line) for line in Path(env["NATIVE_POLICY_TRACE"]).read_text().splitlines()]
        self.assertEqual([row["stage"] for row in trace], ["configure", "refresh", "verify"])
        self.assertEqual(run.finish(), 0)

    def test_failed_native_defining_refresh_blocks_cli_and_preserves_independent_owner(self):
        run, _, env, stage = self.native_cli({"FAIL_NATIVE_REFRESH": "1"})
        refreshed = next(row for row in run.summary["stages"]
                         if row["name"] == "native-agentd-codex-policy-defining-crate-refresh")
        self.assertEqual((refreshed["status"], refreshed["returncode"]), ("failed", 71))
        self.assertEqual(stage["status"], "blocked")
        self.assertNotIn(CLI_ENVIRONMENT, env)
        self.assertFalse((run.output / "agentd-codex/native/codex").exists())
        trace = [json.loads(line) for line in Path(env["NATIVE_POLICY_TRACE"]).read_text().splitlines()]
        self.assertEqual([row["stage"] for row in trace], ["configure"])
        independent = run.stage("independent-owner", [sys.executable, "-c", "pass"], cwd=self.repo)
        self.assertEqual(independent["status"], "passed")
        self.assertEqual(run.finish(), 1)

    def test_native_configuration_failure_blocks_build_and_real_consumers(self):
        run, _, env, stage = self.native_cli({"FAIL_NATIVE_CONFIG": "1"})
        self.assertEqual([row["status"] for row in run.summary["stages"]],
                         ["passed", "failed", "blocked", "blocked", "blocked"])
        self.assertNotIn(CLI_ENVIRONMENT, env)
        consumer = run.stage("worker-tests", [sys.executable, "-c", "raise SystemExit(99)"],
                             cwd=self.repo, depends=(stage,))
        independent = run.stage("other-owner", [sys.executable, "-c", "pass"], cwd=self.repo)
        self.assertEqual((consumer["status"], independent["status"]), ("blocked", "passed"))
        self.assertFalse((run.output / "agentd-codex/native/codex").exists())

    def test_native_policy_failure_cannot_expose_a_successfully_built_cli(self):
        run, _, env, stage = self.native_cli({"FAIL_NATIVE_POLICY": "1"})
        self.assertEqual(stage["status"], "failed")
        self.assertNotIn(CLI_ENVIRONMENT, env)
        self.assertTrue((run.output / "agentd-codex/native/codex").is_file())
        blocked = run.stage("agentd-tests", [sys.executable, "-c", "raise SystemExit(99)"],
                            cwd=self.repo, depends=(stage,))
        self.assertEqual(blocked["status"], "blocked")
        self.assertEqual(run.finish(), 1)

    def test_native_policy_rejects_mixed_mode_without_exposing_cli(self):
        run, _, env, stage = self.native_cli({"BAD_NATIVE_POLICY": "mode"})
        self.assertEqual(stage["status"], "failed")
        self.assertIn("same-policy compiler artifacts", stage["error"])
        self.assertNotIn(CLI_ENVIRONMENT, env)

    def test_native_policy_rejects_another_cargo_log(self):
        run, _, env, stage = self.native_cli({"BAD_NATIVE_POLICY": "log"})
        self.assertEqual(stage["status"], "failed")
        self.assertIn("another Cargo invocation", stage["error"])
        self.assertNotIn(CLI_ENVIRONMENT, env)

    def test_native_policy_retains_original_artifacts_across_target_rebuild(self):
        run, _, _, stage = self.native_cli()
        self.assertEqual(stage["status"], "passed", run.summary)
        receipt = stage["result"]
        retained = receipt["native_policy"]["retained_compiler_artifacts"]
        self.assertEqual(len(retained), 2)
        for item in retained:
            Path(item["original"]["path"]).write_text("later target rebuild\n")
        self.assertTrue(admit_codex_cli(receipt, True)["unchanged"])
        saved = Path(retained[0]["preserved"]["path"])
        saved.write_text("retained evidence tampering\n")
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            admit_codex_cli(receipt, True)

    def test_native_worker_and_agentd_share_configuration_but_preserve_separate_cli(self):
        run, env, _, agentd = self.native_cli()
        worker_env, worker = prepare_codex_cli(run, self.repo, True, env, (), consumer="worker")
        self.assertEqual(worker["status"], "passed", run.summary)
        self.assertNotEqual(worker_env[CLI_ENVIRONMENT], agentd["result"]["executable"])
        self.assertTrue(admit_codex_cli(agentd["result"], True)["unchanged"])
        self.assertTrue(admit_codex_cli(worker["result"], True)["unchanged"])
        self.assertEqual(agentd["result"]["native_policy"]["receipt_root"],
                         worker["result"]["native_policy"]["receipt_root"])
        self.assertEqual(run.finish(), 0)


    def worker_runner(self):
        tools = self.root / "bin"
        tools.mkdir()
        self.native_policy_tools(tools)
        cargo = tools / "cargo"
        cargo.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys
from pathlib import Path
assert "HEPTA_COGNITIVE_TEST_CODEX_EXE" not in os.environ
target = Path(os.environ["CARGO_TARGET_DIR"])
target.mkdir(parents=True, exist_ok=True)
if sys.argv[1] == "clean":
    assert sys.argv[1:] == ["clean", "--locked", "-p", "similar", "--target-dir", str(target)]
    if os.environ.get("FAIL_NATIVE_REFRESH") == "1": raise SystemExit(71)
    defining = target / "libsimilar_fixture.rlib"
    was_cached = defining.exists()
    defining.unlink(missing_ok=True)
    with Path(os.environ["NATIVE_POLICY_TRACE"]).open("a") as output:
        output.write(json.dumps({"stage": "refresh", "target": str(target),
                                 "removed_cached_artifact": was_cached}) + "\n")
    raise SystemExit(0)
if os.environ.get("FAIL_CLI_BUILD") == "1":
    raise SystemExit(27)
native = "--features" in sys.argv
binary = target / "codex"
binary.write_text("#!" + sys.executable + "\nprint(" + repr("native" if native else "default") + ")\n")
binary.chmod(0o755)
if native:
    config = Path(os.environ["CODEX_HIA_SIMILAR_POLICY_CONFIG"])
    assert json.loads(config.read_text())["rustc"] == os.environ["RUSTC"]
    assert Path(os.environ["RUSTC_WRAPPER"]).name == "similar_policy.py"
    defining = target / "libsimilar_fixture.rlib"
    receipts = Path(json.loads(config.read_text())["receipt_root"])
    receipt = receipts / "fixture-defining-receipt.json"
    if defining.exists() and not receipt.exists():
        print("missing defining-crate policy receipt", file=sys.stderr)
        raise SystemExit(74)
    if not defining.exists():
        defining.write_bytes(b"actual fixture defining artifact")
        receipts.mkdir(parents=True, exist_ok=True)
        receipt.write_text("fixture subprocess receipt; not Rust qualification\n")
    (target / "libcodex_apply_patch_fixture.rlib").write_bytes(b"actual fixture native consumer")
artifact = {"reason": "compiler-artifact", "manifest_path": str(Path.cwd() / "cli/Cargo.toml"),
            "target": {"name": "codex", "kind": ["bin"]}, "profile": {"test": False},
            "features": ["hia-native"] if native else [], "fresh": False,
            "executable": str(binary), "filenames": [str(binary)]}
print(json.dumps(artifact))
print(json.dumps({"reason": "compiler-artifact",
                  "manifest_path": str(Path.cwd() / "app-server/Cargo.toml"),
                  "target": {"name": "codex_app_server", "kind": ["lib"]},
                  "profile": {"test": False},
                  "features": ["default", "hia-native"] if native else ["default"], "fresh": False}))
print(json.dumps({"reason": "build-finished", "success": True}))
''')
        cargo.chmod(0o755)
        just = tools / "just"
        just.write_text("#!" + sys.executable + "\n" + r'''
import json, os, subprocess, sys, tomllib
from pathlib import Path
package = sys.argv[sys.argv.index("-p") + 1]
cli = os.environ.get("HEPTA_COGNITIVE_TEST_CODEX_EXE")
if package == "codex-hepta-infer-worker-host":
    observed = subprocess.check_output([cli], text=True).strip()
    assert observed == ("native" if "--features" in sys.argv else "default")
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
report = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('<testsuite tests="1"><testcase classname="worker" name="executed"/></testsuite>')
with Path(os.environ["CAPTURE"]).open("a") as output:
    output.write(json.dumps({"package": package, "command": sys.argv[1:], "cli": cli,
                            "native_directory": os.environ.get("CODEX_HIA_NATIVE_LIB_DIR")}) + "\n")
if package == "codex-hepta-infer-worker-host" and os.environ.get("CHANGE_CLI") == "1":
    with Path(cli).open("a") as output:
        output.write("# changed after execution\n")
print("Summary: 1 test run, 1 passed, 0 skipped", file=sys.stderr)
''')
        just.chmod(0o755)
        output = self.root / "evidence"
        output.mkdir()
        run = validate.Run(output)
        config = output / "nextest.toml"
        config.write_text("[store]\ndir=" + json.dumps(str(output / "nextest")) + "\n")
        environment = {**os.environ, "PATH": str(tools) + os.pathsep + os.environ["PATH"],
                       "CAPTURE": str(self.root / "capture"),
                       "RUSTC": str(self.rustup_shim),
                       "NATIVE_POLICY_TRACE": str(self.root / "native-policy-trace.jsonl"),
                       "CODEX_HIA_NATIVE_LIB_DIR": str(self.root / "native")}
        environment.pop(CLI_ENVIRONMENT, None)
        return run, environment, config

    def test_worker_complete_owner_both_modes_use_bound_cli_and_original_test_arguments(self):
        run, environment, config = self.worker_runner()
        environment[CLI_ENVIRONMENT] = "/an/inherited/unbound/codex"
        package = "codex-hepta-infer-worker-host"
        for native in (False, True):
            validate.owner_tests(run, self.repo, [{"package": package}], native,
                                 config, environment, ())
        observed = [json.loads(row) for row in (self.root / "capture").read_text().splitlines()]
        expected = []
        for mode in ("default", "native"):
            command = ["test", "-p", package, "--locked", "--config-file", str(config),
                       "--profile", "local", "--ignore-default-filter", "--no-tests", "fail",
                       "--retries", "0", "--run-ignored", "all"]
            if mode == "native":
                command += ["--features", package + "/hia-native"]
            expected.append({"package": package, "command": command,
                             "cli": str(run.output / "worker-codex" / mode / "codex"),
                             "native_directory": str(self.root / "native") if mode == "native" else None})
        self.assertEqual(observed, expected)
        self.assertEqual(run.finish(), 0, run.summary)
        self.assertEqual(environment[CLI_ENVIRONMENT], "/an/inherited/unbound/codex")

    def test_worker_cli_does_not_overwrite_the_same_mode_agentd_fixture(self):
        run, environment, config = self.worker_runner()
        environment["CARGO_TARGET_DIR"] = run.summary["cargo_targets"]["default"]
        _, agentd = prepare_codex_cli(run, self.repo, False, environment, ())
        validate.owner_tests(run, self.repo, [{"package": "codex-hepta-infer-worker-host"}],
                             False, config, environment, ())
        worker = next(row for row in run.summary["stages"] if row["name"] == "default-worker-codex-build")
        self.assertNotEqual(agentd["result"]["executable"], worker["result"]["executable"])
        self.assertEqual(agentd["result"]["sha256"], worker["result"]["sha256"])
        self.assertTrue(admit_codex_cli(agentd["result"], False)["unchanged"])
        self.assertTrue(admit_codex_cli(worker["result"], False)["unchanged"])
        self.assertEqual(run.finish(), 0, run.summary)

    def test_failed_worker_cli_blocks_worker_but_preserves_independent_owner_execution(self):
        run, environment, config = self.worker_runner()
        environment["FAIL_CLI_BUILD"] = "1"
        owners = [{"package": "codex-hepta-infer-worker-host"}, {"package": "codex-independent"}]
        validate.owner_tests(run, self.repo, owners, False, config, environment, ())
        self.assertEqual([(row["name"], row["status"]) for row in run.summary["stages"]], [
            ("default-worker-codex-build", "failed"),
            ("default-codex-hepta-infer-worker-host-cli-admission", "blocked"),
            ("default-codex-hepta-infer-worker-host", "blocked"),
            ("default-codex-independent", "passed")])
        observed = [json.loads(row) for row in (self.root / "capture").read_text().splitlines()]
        self.assertEqual([row["package"] for row in observed], ["codex-independent"])
        self.assertEqual(run.finish(), 1)

    def test_worker_cli_changed_after_successful_execution_fails_qualification(self):
        run, environment, config = self.worker_runner()
        environment["CHANGE_CLI"] = "1"
        validate.owner_tests(run, self.repo, [{"package": "codex-hepta-infer-worker-host"}],
                             False, config, environment, ())
        stage = run.summary["stages"][-1]
        self.assertEqual((stage["returncode"], stage["status"]), (0, "failed"))
        self.assertIn("inputs changed", stage["error"])
        self.assertEqual(run.finish(), 1)

    def test_unknown_cli_consumer_cannot_create_a_fixture_outside_its_scope(self):
        run, environment, _ = self.worker_runner()
        with self.assertRaisesRegex(ValueError, "unknown Codex CLI fixture consumer"):
            prepare_codex_cli(run, self.repo, False, environment, (), consumer="../foreign")
        self.assertEqual(run.summary["stages"], [])


class RuntimeFixtureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-runtime-fixture-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "evidence"
        self.output.mkdir()
        self.run = validate.Run(self.output)
        self.repo = Path(__file__).resolve().parents[2]
        self.environment = {**os.environ, "TMPDIR": str(self.output / "tmp"),
                            "PYTHONDONTWRITEBYTECODE": "1", "LD_PRELOAD": "/unrecorded/interposer.so"}

    def runner(self):
        binary = self.root / "bin"
        binary.mkdir()
        just = binary / "just"
        just.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys, tomllib
from pathlib import Path
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
report = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('<testsuite tests="1"><testcase name="executed"/></testsuite>')
with Path(os.environ["CAPTURE"]).open("a") as output:
    output.write(json.dumps({"package": sys.argv[sys.argv.index("-p") + 1],
                            "preload": os.environ.get("LD_PRELOAD")}) + "\n")
print("Summary: 1 test run, 1 passed, 0 skipped", file=sys.stderr)
''')
        just.chmod(0o755)
        environment = {**self.environment, "PATH": str(binary) + os.pathsep + os.environ["PATH"],
                       "CAPTURE": str(self.root / "capture")}
        config = self.output / "nextest.toml"
        config.write_text("[store]\ndir=" + json.dumps(str(self.output / "nextest")) + "\n")
        return environment, config

    def test_real_marker_scoped_probe_and_both_mode_environment_isolation(self):
        owners = [{"package": "codex-hepta-runtime"}, {"package": "codex-independent"}]
        support = prepare_runtime_support(self.run, self.repo, owners, self.environment)
        self.assertEqual(support["stage"]["status"], "passed", self.run.summary)
        self.assertEqual(support["stage"]["result"]["checks"], 9)
        environment, config = self.runner()
        for native in (False, True):
            validate.owner_tests(self.run, self.repo, owners, native, config, environment, (), support)
        observed = [json.loads(row) for row in (self.root / "capture").read_text().splitlines()]
        self.assertEqual(observed, [
            {"package": "codex-hepta-runtime", "preload": support["library"]},
            {"package": "codex-independent", "preload": None}] * 2)
        self.assertEqual(environment["LD_PRELOAD"], "/unrecorded/interposer.so")
        self.assertEqual(self.run.finish(), 0)

    def test_unavailable_fixture_blocks_runtime_and_keeps_other_owner_running(self):
        environment, config = self.runner()
        owners = [{"package": "codex-hepta-runtime"}, {"package": "codex-independent"}]
        validate.owner_tests(self.run, self.repo, owners, False, config, environment, ())
        self.assertEqual([item["status"] for item in self.run.summary["stages"]], ["blocked", "passed"])
        self.assertEqual(json.loads((self.root / "capture").read_text()),
                         {"package": "codex-independent", "preload": None})

    def test_changed_fixture_cannot_build_or_satisfy_runtime_prerequisite(self):
        repo = self.root / "changed-source"
        from runtime_test_support import SOURCE
        source = repo / SOURCE
        source.parent.mkdir(parents=True)
        source.write_text("int fsync(int fd) { return 0; }\n")
        support = prepare_runtime_support(self.run, repo, [{"package": "codex-hepta-runtime"}],
                                          self.environment)
        self.assertEqual([item["status"] for item in self.run.summary["stages"]],
                         ["failed", "blocked", "blocked"])
        self.assertEqual(support["stage"]["status"], "blocked")
        self.assertFalse(Path(support["library"]).exists())


class CoreRuntimeRouteTests(unittest.TestCase):
    """Use the real stage machinery while mocking only Cargo and helper work."""
    def exercise(self, native, direct, returncode):
        with tempfile.TemporaryDirectory(prefix="core-route-") as directory:
            root = Path(directory)
            output = root / "output"
            output.mkdir()
            config = root / "nextest.toml"
            config.write_text('[store]\ndir=' + json.dumps(str(root / "junit")) + '\n')
            junit = root / "junit/local/junit.xml"
            junit.parent.mkdir(parents=True)
            run = validate.Run(output)
            run.summary["complete_consumer_gate_enabled"] = True
            mode = "native" if native else "default"
            label = mode + "-codex-core" + ("" if direct else "-complete-support")
            events = []
            configuration = {"path": str(config), "sha256": "controller-fixture"}
            def prepare(run, repo, actual_native, cfg, env, deps, label=None):
                self.assertEqual(actual_native, native)
                events.append("prepare")
                name = label or mode + "-codex-core"
                built = run.stage(name + "-support-build", check=lambda _: {"fixture_only": True}, depends=deps)
                return {**env, "CORE_TEST_BINDING": "helpers-built"}, (*deps, built), {}
            def capture(run, repo, package, actual_native, cfg, env, deps, name, **kwargs):
                self.assertEqual((package, actual_native), ("codex-core", native))
                self.assertEqual(env["CORE_TEST_BINDING"], "helpers-built")
                events.append("capture")
                return run.stage(name + "-compiled-custody", depends=deps,
                    check=lambda _: {"compiled_test_ids": [["codex-core", "current::case"]],
                                     "inventory": {}, "configuration": configuration, "preserved": {}})
            def bind(repo, cfg, env, state, current, out, name, run=None):
                self.assertIsNotNone(run)
                self.assertEqual(current["status"], "passed")
                self.assertEqual(current["result"]["compiled_test_ids"], [["codex-core", "current::case"]])
                self.assertEqual(name, label)
                events.append("bind")
                env["CORE_TEST_BINDING"] = "fresh-inventory-bound"
                return {"fixture_only": True}
            def command(argv, **kwargs):
                events.append("test")
                self.assertEqual(argv[:4], ["just", "test", "-p", "codex-core"])
                for flag, value in (("--run-ignored", "all"), ("--no-tests", "fail"), ("--retries", "0")):
                    self.assertEqual(argv[argv.index(flag) + 1], value)
                self.assertEqual("--features" in argv, native)
                self.assertEqual(kwargs["env"]["CORE_TEST_BINDING"], "fresh-inventory-bound")
                junit.write_text('<testsuites><testsuite tests="1"><testcase classname="codex-core" name="current::case"/></testsuite></testsuites>')
                kwargs["stderr"].write(b"1 passed, 0 skipped\n")
                return SimpleNamespace(returncode=returncode)
            def post(repo, cfg, env, state, completed=False, run=None):
                self.assertIsNotNone(run)
                self.assertTrue(completed)
                events.append("post")
                return {"fixture_only": True}
            core = validate.core_test_support
            with patch.object(core, "prepare_support", side_effect=prepare), \
                 patch.object(core, "admit_runtime", side_effect=bind), \
                 patch.object(core, "recheck", side_effect=post), \
                 patch.object(validate.core_workspace, "prepare_runtime",
                              side_effect=lambda run, repo, native, cfg, env, deps, captured, name:
                              ({}, (*deps, captured), captured)), \
                 patch.object(validate.core_workspace, "recheck", return_value={"fixture_only": True}), \
                 patch.object(validate.qualification, "capture_stage", side_effect=capture), \
                 patch.object(validate.qualification, "verify_execution", return_value={"fixture_only": True}) as exact, \
                 patch.object(validate.subprocess, "run", side_effect=command):
                if direct:
                    validate.owner_tests(run, root, [{"package": "codex-core"}], native, config, {}, ())
                else:
                    fn = (validate.qualification.additional_native_packages if native
                          else validate.qualification.additional_default_packages)
                    fn(run, root, config, {}, (), validate.owner_command, validate.junit_result,
                       packages=("codex-core",))
            self.assertEqual(events, ["prepare", "capture", "bind", "test", "post"])
            exact.assert_called_once()
            stages = {row["name"]: row for row in run.summary["stages"]}
            self.assertEqual(stages[label]["status"], "passed" if returncode == 0 else "failed")
            self.assertEqual(stages[label + "-support-posthash"]["status"], "passed")

    def test_direct_default_and_native_owner_bind_after_current_custody(self):
        for native in (False, True):
            with self.subTest(native=native):
                self.exercise(native, True, 0)

    def test_ci_default_and_native_owner_bind_after_current_custody(self):
        for native in (False, True):
            with self.subTest(native=native):
                self.exercise(native, False, 0)

    def test_direct_and_ci_product_failure_still_rechecks_helpers(self):
        for native in (False, True):
            for direct in (False, True):
                with self.subTest(native=native, direct=direct):
                    self.exercise(native, direct, 7)



class CoreWorkspaceRuntimeRouteTests(unittest.TestCase):
    """Preserve full current IDs and policy while routing runtime metadata."""
    def exercise(self, native, direct, returncode, helper_post_fails=False, complete=True):
        with tempfile.TemporaryDirectory(prefix="core-workspace-route-") as directory:
            root = Path(directory)
            output = root / "output"
            output.mkdir()
            config = root / "nextest.toml"
            config.write_text('[store]\ndir=' + json.dumps(str(root / "junit")) + '\n')
            junit = root / "junit/local/junit.xml"
            junit.parent.mkdir(parents=True)
            run = validate.Run(output)
            run.summary["complete_consumer_gate_enabled"] = complete
            mode = "native" if native else "default"
            label = mode + "-codex-core" + ("" if direct else "-complete-support")
            ids = [["codex-core", "current::first"], ["codex-core", "current::second"]]
            events = []
            def helpers(run, repo, actual_native, cfg, env, deps, label=None):
                self.assertEqual(actual_native, native)
                events.append("helpers")
                built = run.stage((label or mode + "-codex-core") + "-support-build", depends=deps,
                                  check=lambda _: {"fixture_only": True})
                return dict(env), (*deps, built), {}
            def capture(run, repo, package, actual_native, cfg, env, deps, name, **kwargs):
                self.assertEqual((package, actual_native), ("codex-core", native))
                events.append("capture")
                return run.stage(name + "-compiled-custody", depends=deps,
                    check=lambda _: {"compiled_test_ids": ids, "inventory": {"path": "original"},
                                     "configuration": {"path": str(config)}, "preserved": {}})
            def workspace(run, repo, actual_native, cfg, env, deps, captured, name):
                self.assertEqual(captured["result"]["compiled_test_ids"], ids)
                self.assertEqual(actual_native, native)
                events.append("workspace")
                state = {"ready": True, "native": native, "runtime": str(root / "runtime-copy"),
                         "configuration": {"path": str(config)},
                         "cargo_metadata": {"path": str(root / "cargo-metadata.json")},
                         "binaries_metadata": {"path": str(root / "binaries-metadata.json")}}
                relocated = run.stage(name + "-runtime-compiled-custody", depends=(*deps, captured),
                    check=lambda _: {**captured["result"], "inventory": {"path": "relocated"}})
                return state, (*deps, captured, relocated), relocated
            def bound(repo, cfg, env, state, captured, out, name, run=None):
                self.assertEqual(captured["result"]["compiled_test_ids"], ids)
                self.assertEqual(captured["result"]["inventory"]["path"], "relocated")
                events.append("bind")
                return {"fixture_only": True}
            def command(argv, **kwargs):
                events.append("test")
                self.assertEqual(argv[:2], ["just", "test"])
                self.assertEqual(argv[argv.index("--workspace-remap") + 1], str(root / "runtime-copy/codex-rs"))
                self.assertEqual(argv[argv.index("--cargo-metadata") + 1], str(root / "cargo-metadata.json"))
                self.assertEqual(argv[argv.index("--binaries-metadata") + 1], str(root / "binaries-metadata.json"))
                self.assertFalse({"-p", "--locked", "--features"} & set(argv))
                for flag, value in (("--config-file", str(config)), ("--profile", "local"),
                                    ("--run-ignored", "all"), ("--no-tests", "fail"), ("--retries", "0")):
                    self.assertEqual(argv[argv.index(flag) + 1], value)
                self.assertIn("--ignore-default-filter", argv)
                if not direct:
                    self.assertEqual(argv[argv.index("--test-threads") + 1], "2")
                junit.write_text('<testsuites><testsuite tests="2">' + ''.join(
                    '<testcase classname="codex-core" name="' + name + '"/>' for _, name in ids
                ) + '</testsuite></testsuites>')
                kwargs["stderr"].write(b"2 passed, 0 skipped\n")
                return SimpleNamespace(returncode=returncode)
            def post_helpers(*args, **kwargs):
                self.assertTrue(kwargs["completed"])
                events.append("helper-post")
                if helper_post_fails:
                    raise ValueError("independent helper-post failure control")
                return {"fixture_only": True}
            def post_workspace(state, **kwargs):
                self.assertTrue(kwargs["completed"])
                self.assertEqual(kwargs["label"], label)
                events.append("workspace-post")
                return {"fixture_only": True}
            core, remap = validate.core_test_support, validate.core_workspace
            with patch.object(core, "prepare_support", side_effect=helpers), \
                 patch.object(core, "admit_runtime", side_effect=bound), \
                 patch.object(core, "recheck", side_effect=post_helpers), \
                 patch.object(remap, "prepare_runtime", side_effect=workspace), \
                 patch.object(remap, "recheck", side_effect=post_workspace), \
                 patch.object(validate.qualification, "capture_stage", side_effect=capture), \
                 patch.object(validate.qualification, "verify_execution", return_value={"fixture_only": True}) as exact, \
                 patch.object(validate.subprocess, "run", side_effect=command):
                if direct:
                    validate.owner_tests(run, root, [{"package": "codex-core"}], native, config, {}, ())
                else:
                    fn = (validate.qualification.additional_native_packages if native
                          else validate.qualification.additional_default_packages)
                    fn(run, root, config, {}, (), validate.owner_command, validate.junit_result,
                       packages=("codex-core",))
            self.assertEqual(events, ["helpers", "capture", "workspace", "bind", "test", "helper-post", "workspace-post"])
            self.assertEqual(exact.call_args.args[0]["result"]["inventory"]["path"], "relocated")
            self.assertEqual(exact.call_args.args[0]["result"]["compiled_test_ids"], ids)
            stages = {row["name"]: row for row in run.summary["stages"]}
            self.assertIs(exact.call_args.kwargs["original_stage"], stages[label + "-compiled-custody"])
            self.assertEqual(exact.call_args.kwargs["original_stage"]["result"]["inventory"]["path"], "original")
            self.assertEqual(stages[label]["status"], "passed" if returncode == 0 else "failed")
            self.assertEqual(stages[label + "-support-posthash"]["status"], "failed" if helper_post_fails else "passed")
            self.assertEqual(stages[label + "-runtime-posthash"]["status"], "passed")

    def test_direct_default_and_native_reuse_current_metadata_and_policy(self):
        for native in (False, True):
            with self.subTest(native=native):
                self.exercise(native, True, 0)


    def test_noncomplete_default_and_native_still_bind_full_current_custody(self):
        for native in (False, True):
            for returncode in (0, 7):
                with self.subTest(native=native, returncode=returncode):
                    self.exercise(native, True, returncode, complete=False)

    def test_ci_default_and_native_reuse_current_metadata_and_policy(self):
        for native in (False, True):
            with self.subTest(native=native):
                self.exercise(native, False, 0)

    def test_product_failure_preserves_both_independent_postflights(self):
        for native in (False, True):
            for direct in (False, True):
                with self.subTest(native=native, direct=direct):
                    self.exercise(native, direct, 7)

    def test_helper_postflight_failure_does_not_skip_workspace_postflight(self):
        for direct in (False, True):
            with self.subTest(direct=direct):
                self.exercise(False, direct, 0, helper_post_fails=True)


if __name__ == "__main__":
    unittest.main()
