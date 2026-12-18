"""Check complete Cargo forwarding routes and real runtime fault-fixture isolation."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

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

    def write_log(self, artifact=None, finished=True, duplicate=False):
        rows = [self.artifact if artifact is None else artifact]
        if duplicate:
            rows += rows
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

    def worker_runner(self):
        tools = self.root / "bin"
        tools.mkdir()
        cargo = tools / "cargo"
        cargo.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys
from pathlib import Path
assert "HEPTA_COGNITIVE_TEST_CODEX_EXE" not in os.environ
if os.environ.get("FAIL_CLI_BUILD") == "1":
    raise SystemExit(27)
native = "--features" in sys.argv
target = Path(os.environ["CARGO_TARGET_DIR"])
target.mkdir(parents=True, exist_ok=True)
binary = target / "codex"
binary.write_text("#!" + sys.executable + "\nprint(" + repr("native" if native else "default") + ")\n")
binary.chmod(0o755)
artifact = {"reason": "compiler-artifact", "manifest_path": str(Path.cwd() / "cli/Cargo.toml"),
            "target": {"name": "codex", "kind": ["bin"]}, "profile": {"test": False},
            "features": ["hia-native"] if native else [], "fresh": False,
            "executable": str(binary), "filenames": [str(binary)]}
print(json.dumps(artifact))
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


if __name__ == "__main__":
    unittest.main()
