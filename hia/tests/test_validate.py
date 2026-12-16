"""Behavioral tests for validation selection, execution and honest failure reports."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SPEC = importlib.util.spec_from_file_location("hia_validate", Path(__file__).resolve().parents[1] / "validate.py")
validate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-validation-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / "output"
        self.output.mkdir()
        self.run = validate.Run(self.output)

    def command(self, script):
        return [sys.executable, "-c", script]

    def test_failure_keeps_logs_and_does_not_stop_independent_work(self):
        failed = self.run.stage("first", self.command(
            "import sys; print('out'); print('err', file=sys.stderr); sys.exit(7)"),
            cwd=self.root)
        marker = self.root / "ran"
        passed = self.run.stage("second", self.command(
            "from pathlib import Path; Path('ran').write_text('executed')"), cwd=self.root)
        blocked = self.run.stage("dependent", self.command("raise RuntimeError('must not run')"),
                                 cwd=self.root, depends=(failed,))
        self.assertEqual([failed["status"], passed["status"], blocked["status"]],
                         ["failed", "passed", "blocked"])
        self.assertEqual((failed["returncode"], marker.read_text()), (7, "executed"))
        self.assertEqual(Path(failed["stdout"]).read_text(), "out\n")
        self.assertEqual(Path(failed["stderr"]).read_text(), "err\n")
        self.assertEqual(self.run.finish(), 1)
        self.assertEqual(json.loads((self.output / "summary.json").read_text())["status"], "failed")

    def test_command_zero_exit_cannot_hide_missing_zero_or_skipped_checks(self):
        for index, payload in enumerate((None, {"passed": True, "checks": 0},
                                        {"passed": True, "checks": 3, "skipped": 1},
                                        {"passed": False, "checks": 3})):
            with self.subTest(payload=payload):
                report = self.root / f"report-{index}.json"
                script = "pass" if payload is None else (
                    "from pathlib import Path; Path(" + repr(str(report)) + ").write_text(" +
                    repr(json.dumps(payload)) + ")")
                stage = self.run.stage(f"probe-{index}", self.command(script), cwd=self.root,
                    check=lambda _, p=report: validate.positive_report(p, "checks"))
                self.assertEqual((stage["returncode"], stage["status"]), (0, "failed"))


    def test_admission_record_list_counts_successful_rejections(self):
        report = self.root / "current-admission.json"
        value = {"schema": "codex.hia.current-build-admission.v1", "passed": True,
                 "skipped": 0, "checks": [
                     {"name": "current-complete-network-admission", "accepted": True},
                     {"name": "changed-B2-image", "accepted": False,
                      "reason": "native input identity mismatch"}]}
        report.write_text(json.dumps(value))
        self.assertEqual(validate.positive_report(report, "checks")["checks"], 2)
        for changes in ({"checks": []}, {"passed": False}, {"skipped": 1},
                        {"status": "failed"}, {"checks": ["unstructured"]}):
            with self.subTest(changes=changes):
                report.write_text(json.dumps({**value, **changes}))
                with self.assertRaises(ValueError):
                    validate.positive_report(report, "checks")

    def test_nonzero_exit_cannot_be_overridden_by_a_passing_report(self):
        report = self.root / "passing.json"
        report.write_text('{"passed": true, "checks": 2}')
        item = self.run.stage("reported-pass", self.command("raise SystemExit(8)"), cwd=self.root,
                              check=lambda _: validate.positive_report(report, "checks"))
        self.assertEqual((item["status"], item["returncode"], item["result"]["checks"]),
                         ("failed", 8, 2))

    def test_junit_rejects_zero_skip_failures_and_missing_case_records(self):
        log = self.root / "stderr"
        log.write_text("Summary: 1 test run, 1 passed, 0 skipped\n")
        report = self.root / "junit.xml"
        for xml in ('<testsuite tests="0"/>',
                    '<testsuite tests="1"><testcase><skipped/></testcase></testsuite>',
                    '<testsuite tests="1"><testcase><failure/></testcase></testsuite>',
                    '<testsuite tests="2"><testcase/></testsuite>'):
            with self.subTest(xml=xml):
                report.write_text(xml)
                with self.assertRaises(ValueError):
                    validate.junit_result(report, log)
        report.write_text('<testsuite tests="1"><testcase name="real"/></testsuite>')
        self.assertEqual(validate.junit_result(report, log)["tests"], 1)
        log.write_text("Summary: 1 test run, 1 passed, 2 skipped\n")
        with self.assertRaises(ValueError):
            validate.junit_result(report, log)

    def make_manifest(self):
        repo = self.root / "repo"
        (repo / "hia").mkdir(parents=True)
        crate = repo / "codex-rs/example"
        crate.mkdir(parents=True)
        (crate / "Cargo.toml").write_text(
            '[package]\nname = "codex-example"\n[features]\nhia-native = []\n')
        (crate / "build.rs").write_text('fn main() { hia::link_native("alpha"); }\n')
        source = repo / "hia/alpha.hepta"
        source.write_text("test fixture for inventory binding\n")
        (repo / "hia/toolchain.json").write_text(json.dumps({
            "schema": "codex.hia.toolchain.v1", "revision": "a" * 40,
            "target": "x86_64-unknown-linux-gnu", "modules": ["alpha"]}))
        (repo / "hia/joint_module_roles.json").write_text(json.dumps({
            "schema": "codex.hia.joint-module-roles.v1", "modules": [{
                "module": "alpha", "role": "current_opt_in_production",
                "hia_source": "hia/alpha.hepta", "source_sha256": validate.sha(source),
                "entry_profile": "borrowed-buffers-u32-v1",
                "production_link_sites": ["codex-rs/example/build.rs"]}]}))
        return repo

    def test_selection_is_derived_from_real_links_and_rejects_unlisted_consumers(self):
        repo = self.make_manifest()
        selected = validate.manifest(repo)
        self.assertEqual(selected["owners"], [{
            "package": "codex-example", "path": "codex-rs/example", "modules": ["alpha"]}])
        extra = repo / "codex-rs/unlisted"
        extra.mkdir()
        (extra / "Cargo.toml").write_text(
            '[package]\nname = "codex-unlisted"\n[features]\nhia-native = []\n')
        (extra / "build.rs").write_text('fn main() { hia::link_native("alpha"); }\n')
        with self.assertRaisesRegex(ValueError, "actual native link sites"):
            validate.manifest(repo)

    def test_bridged_domain_selects_actual_consumer_and_requires_native_forwarding(self):
        repo = self.make_manifest()
        domain = repo / "codex-rs/domain"
        domain.mkdir()
        (repo / "codex-rs/Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-example = { path = "example" }\n')
        bridge = repo / "codex-rs/example"
        (bridge / "Cargo.toml").write_text(
            '[package]\nname = "codex-example"\n[features]\n'
            'hia-native = []\nalpha = ["hia-native"]\n')
        (bridge / "build.rs").write_text(
            'fn main() { if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() '
            '{ hia::link_native("alpha"); } }\n')
        declaration = ('[package]\nname = "codex-domain"\n[features]\n'
            'hia-native = ["dep:codex-example", "codex-example/alpha"]\n'
            '[dependencies]\ncodex-example = { workspace = true, optional = true }\n')
        (domain / "Cargo.toml").write_text(declaration)
        roles_path = repo / "hia/joint_module_roles.json"
        roles = json.loads(roles_path.read_text())
        roles["modules"][0]["consumer_packages"] = [
            {"package": "codex-domain", "path": "codex-rs/domain"}]
        roles_path.write_text(json.dumps(roles))
        selected = validate.manifest(repo)
        self.assertEqual(selected["owners"], [
            {"package": "codex-domain", "path": "codex-rs/domain", "modules": ["alpha"]}])
        self.assertEqual(selected["link_owners"][0]["package"], "codex-example")
        for broken in (declaration.replace(', "codex-example/alpha"', ''),
                       declaration.replace("optional = true", "optional = false")):
            with self.subTest(declaration=broken):
                (domain / "Cargo.toml").write_text(broken)
                with self.assertRaises(ValueError):
                    validate.manifest(repo)
        (domain / "Cargo.toml").write_text(declaration)
        (repo / "codex-rs/Cargo.toml").write_text(
            '[workspace.dependencies]\ncodex-example = { path = "domain" }\n')
        with self.assertRaisesRegex(ValueError, "dependency path"):
            validate.manifest(repo)

    def test_declared_production_module_cannot_omit_real_consumers(self):
        repo = self.make_manifest()
        path = repo / "hia/joint_module_roles.json"
        roles = json.loads(path.read_text())
        roles["modules"][0]["consumer_packages"] = []
        path.write_text(json.dumps(roles))
        with self.assertRaisesRegex(ValueError, "consumer packages"):
            validate.manifest(repo)

    def test_changed_source_is_not_admitted_by_an_unchanged_manifest(self):
        repo = self.make_manifest()
        (repo / "hia/alpha.hepta").write_text("changed input\n")
        with self.assertRaisesRegex(ValueError, "source hash"):
            validate.manifest(repo)

    def test_owner_invocations_select_each_mode_and_keep_the_actual_junit(self):
        repo = self.root / "repo"
        (repo / "codex-rs").mkdir(parents=True)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        executable = bin_dir / "just"
        executable.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys, tomllib
from pathlib import Path
target = Path(os.environ["CARGO_TARGET_DIR"])
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
report = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('<testsuite tests="1"><testcase name="executed"/></testsuite>')
with Path(os.environ["CAPTURE"]).open("a") as output:
    output.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(),
        "target": str(target), "native": os.environ.get("CODEX_HIA_NATIVE_LIB_DIR")}) + "\n")
print("Summary: 1 test run, 1 passed, 0 skipped", file=sys.stderr)
raise SystemExit(int(os.environ.get("EXIT_CODE", "0")))
''')
        executable.chmod(0o755)
        capture = self.root / "capture"
        env = {**os.environ, "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
               "CAPTURE": str(capture), "CODEX_HIA_NATIVE_LIB_DIR": str(self.root / "native")}
        self.run.summary["cargo_targets"] = {mode: str(self.root / ("reused-" + mode))
                                             for mode in ("default", "native")}
        owners = [{"package": "codex-example", "modules": ["alpha"]}]
        prior = self.output / "nextest/local/junit.xml"
        prior.parent.mkdir(parents=True)
        prior.write_text("<previous-attempt/>")
        config = self.root / "nextest.toml"
        config.write_text("[store]\ndir = " + json.dumps(str(self.output / "nextest")) + "\n")
        for native in (False, True):
            validate.owner_tests(self.run, repo, owners, native, config, env, ())
        invocations = [json.loads(line) for line in capture.read_text().splitlines()]
        self.assertEqual(len(invocations), 2)
        self.assertEqual((self.output / "reports/default-codex-example-previous.xml").read_text(),
                         "<previous-attempt/>")
        self.assertIsNone(invocations[0]["native"])
        self.assertEqual(invocations[1]["native"], str(self.root / "native"))
        self.assertNotIn("--features", invocations[0]["args"])
        self.assertEqual(invocations[1]["args"][-2:], ["--features", "codex-example/hia-native"])
        self.assertEqual([x["target"] for x in invocations],
                         [str(self.root / "reused-default"), str(self.root / "reused-native")])
        self.assertEqual([row["result"]["tests"] for row in self.run.summary["stages"]], [1, 1])
        self.assertTrue(all(Path(row["result"]["junit"]).is_file()
                            for row in self.run.summary["stages"]))
        self.assertEqual(self.run.finish(), 0)
        validate.owner_tests(self.run, repo, [{"package": "codex-failing"}], True, config,
                             {**env, "EXIT_CODE": "1"}, ())
        self.assertEqual(self.run.finish(), 1)
        self.assertTrue((self.output / "reports/native-codex-failing.xml").is_file())


    def test_real_nextest_writes_to_configured_store_independent_of_cargo_cache(self):
        repo = self.root / "real-repo"
        crate = repo / "codex-rs"
        (crate / "src").mkdir(parents=True)
        (crate / ".config").mkdir()
        (crate / "Cargo.toml").write_text(
            '[package]\nname = "codex-report-fixture"\nversion = "0.0.0"\n'
            'edition = "2021"\n[workspace]\n')
        (crate / "src/lib.rs").write_text(
            '#[test]\nfn real_process_runs() { '
            'assert!(std::env::current_dir().unwrap().is_dir()); }\n')
        (crate / "justfile").write_text(
            'test *args:\n    cargo nextest run --no-fail-fast {{args}}\n')
        (crate / ".config/nextest.toml").write_text(
            '[profile.default.junit]\npath = "junit.xml"\n'
            '[profile.local]\ninherits = "default"\n'
            '[profile.local.junit]\npath = "junit.xml"\n')
        subprocess.run(["cargo", "generate-lockfile"], cwd=crate, check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        config = self.output / "nextest.toml"
        store = self.output / "nextest"
        record = validate.write_nextest_configuration(repo, config, store)
        self.assertEqual(tomllib.loads(config.read_text())["store"]["dir"], str(store))
        self.assertEqual(record["sha256"], validate.sha(config))
        self.run.summary["cargo_targets"]["default"] = str(self.root / "real-cargo-cache")
        validate.owner_tests(self.run, repo, [{"package": "codex-report-fixture"}],
                             False, config, dict(os.environ), ())
        self.assertEqual(self.run.summary["stages"][-1]["status"], "passed",
                         self.run.summary["stages"][-1])
        self.assertEqual(self.run.summary["stages"][-1]["result"]["tests"], 1)
        self.assertTrue((store / "local/junit.xml").is_file())
        self.assertFalse((crate / "target/nextest").exists())

    def test_oracle_uses_exact_history_and_never_falls_back_to_current_code(self):
        repo = self.root / "history"
        (repo / "codex-rs/example").mkdir(parents=True)
        (repo / "hia/tests").mkdir(parents=True)
        owner = repo / "codex-rs/example/original.rs"
        owner.write_text("original independent oracle\n")
        for args in (["init", "-q"], ["add", "codex-rs"], ["-c", "user.name=Fixture",
                     "-c", "user.email=fixture@example.invalid", "commit", "-qm", "oracle"]):
            subprocess.run(["git", *args], cwd=repo, check=True)
        revision = validate.git(repo, "rev-parse", "HEAD")
        declaration = repo / "hia/tests/test_responses_dispatch_abi.py"
        declaration.write_text(f"ORIGINAL = {revision!r}\nOWNER = 'codex-rs/example/original.rs'\n"
                               f"OWNER_SHA = {validate.sha(owner)!r}\n")
        owner.write_text("current implementation must not become its own oracle\n")
        self.assertEqual(validate.admit_git_oracles(repo)[0]["revision"], revision)
        declaration.write_text(declaration.read_text().replace(revision, "b" * 40))
        with self.assertRaisesRegex(ValueError, "missing historical oracle " + "b" * 40):
            validate.admit_git_oracles(repo)

    def test_existing_output_is_preserved(self):
        marker = self.output / "prior-evidence"
        marker.write_text("keep this attempt")
        repo = self.root / "repo"
        repo.mkdir()
        result = subprocess.run([sys.executable, str(Path(validate.__file__)),
                                 "--repo", str(repo), "--output", str(self.output)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already exists", result.stderr)
        self.assertEqual(marker.read_text(), "keep this attempt")


if __name__ == "__main__":
    unittest.main()
