"""Negative controls for Hepta artifact custody; these fixtures are not product qualification."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hepta_cli_support as support
import hepta_cli_probe as probe
import runtime_test_support as runtime
import validation_matrix as matrix


class HeptaArtifactTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-hepta-custody-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        for name in support.source_inputs():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture source\n")
        (self.repo / runtime.CLI_MANIFEST).write_text(
            '[package]\nname="codex-cli"\n[[bin]]\nname="hepta"\npath="src/hepta.rs"\n')
        self.target = self.root / "target"
        self.target.mkdir()
        self.binary = self.target / "hepta"
        self.binary.write_text("#!/bin/sh\nexit 0\n")
        self.binary.chmod(0o755)
        self.output = self.root / "run"
        (self.output / "logs").mkdir(parents=True)
        (self.output / "reports").mkdir()
        self.log = self.output / "logs/default-hepta-cli-build.stdout"
        self.snapshot = self.output / "hepta-cli/default/hepta"
        self.rows = self.artifacts(False)

    def artifacts(self, native):
        features = ["hia-native"] if native else []
        rows = [{"reason": "compiler-artifact", "manifest_path": str(self.repo / runtime.CLI_MANIFEST),
                 "target": {"name": "hepta", "kind": ["bin"],
                            "src_path": str(self.repo / "codex-rs/cli/src/hepta.rs")},
                 "profile": {"test": False}, "features": features, "fresh": False,
                 "executable": str(self.binary), "filenames": [str(self.binary)]}]
        for root, name in support.LIBRARIES:
            rows.append({"reason": "compiler-artifact", "manifest_path": str(self.repo / root / "Cargo.toml"),
                         "target": {"name": name, "kind": ["lib"], "src_path": str(self.repo / root / "src/lib.rs")},
                         "profile": {"test": False}, "features": features})
        rows.append({"reason": "build-finished", "success": True})
        return rows

    def write_log(self, rows=None):
        self.log.write_text("".join(json.dumps(row) + "\n" for row in (rows or self.rows)))

    def bind(self, native=False):
        self.write_log()
        return support.bind(self.repo, self.log, self.target, native, self.snapshot)

    def runtime_report(self, receipt):
        log = self.output / "reports/default-hepta-cli-runtime.server.log"
        log.write_text("fixture-only runtime transcript; not an executed product\n")
        return {"schema": "codex.hia.hepta-entrypoint-runtime.v1", "passed": True, "skipped": 0,
                "executable": receipt["executable"], "executable_sha256": receipt["sha256"],
                "completed_checks": len(probe.CHECKS),
                "checks": [{"name": name, "passed": True} for name in probe.CHECKS],
                "fixture_revision": probe.FIXTURE_REVISION, "state_unchanged": True,
                "restart_qualified": True, "whole_product_rewritten": False,
                "server_log": runtime.cli_file_binding(log)}

    def replay_fixture(self):
        receipt = self.bind()
        report = self.output / "reports/default-hepta-cli-runtime.json"
        value = self.runtime_report(receipt)
        report.write_text(json.dumps(value))
        summary = {"source_root": str(self.repo), "output_root": str(self.output),
                   "cargo_targets": {"default": str(self.target)}, "stages": [
                       {"name": "default-hepta-cli-build", "stdout": str(self.log), "result": receipt},
                       {"name": "default-hepta-cli-runtime", "result": {
                           "report": str(report), "sha256": runtime.digest(report),
                           "checks": len(probe.CHECKS), "entrypoint_sha256": receipt["sha256"]}}]}
        entries = {}
        for path in [*receipt["input_hashes"], value["server_log"]["path"], str(report)]:
            path = Path(path)
            if path.is_relative_to(self.output):
                entries[path.relative_to(self.output).as_posix()] = {
                    **runtime.cli_file_binding(path), "mode": path.stat().st_mode & 0o7777}
        transported = self.root / "downloaded"
        shutil.copytree(self.output, transported)
        return summary, entries, transported

    def test_actual_entrypoint_is_preserved_with_each_production_library(self):
        receipt = self.bind()
        self.assertEqual(support.admit(receipt, False), {
            "executable": str(self.snapshot), "sha256": runtime.digest(self.binary), "unchanged": True})
        self.assertEqual(self.snapshot.read_bytes(), self.binary.read_bytes())
        self.assertEqual(set(receipt["library_features"]), {name for _, name in support.LIBRARIES})
        self.assertEqual(support.command(True), ["cargo", "build", "--locked", "-p", "codex-cli",
            "--bin", "hepta", "--message-format=json", "--features", "codex-cli/hia-native"])

    def test_codex_or_test_binary_cannot_stand_in_for_hepta(self):
        for field, value in (("name", "codex"), ("kind", ["test"]), ("src_path", str(self.repo / "codex-rs/cli/src/main.rs"))):
            with self.subTest(field=field):
                rows = copy.deepcopy(self.rows)
                rows[0]["target"][field] = value
                self.write_log(rows)
                with self.assertRaises(ValueError):
                    support.bind(self.repo, self.log, self.target, False, self.snapshot)
        self.rows[0]["profile"]["test"] = True
        with self.assertRaises(ValueError):
            self.bind()

    def test_native_requires_every_real_library_feature(self):
        for index in range(1, len(support.LIBRARIES) + 1):
            with self.subTest(library=index):
                self.rows = self.artifacts(True)
                self.rows[index]["features"] = []
                with self.assertRaisesRegex(ValueError, "feature mode differs"):
                    self.bind(True)

    def test_duplicate_missing_or_wrong_library_cannot_pass(self):
        for change in ("duplicate", "missing", "source", "test"):
            with self.subTest(change=change):
                self.rows = self.artifacts(False)
                if change == "duplicate":
                    self.rows.append(copy.deepcopy(self.rows[1]))
                elif change == "missing":
                    self.rows.pop(1)
                elif change == "source":
                    self.rows[1]["target"]["src_path"] += ".different"
                else:
                    self.rows[1]["profile"]["test"] = True
                with self.assertRaises(ValueError):
                    self.bind()

    def test_default_cannot_accidentally_enable_native(self):
        self.rows[2]["features"] = ["hia-native"]
        with self.assertRaisesRegex(ValueError, "feature mode differs"):
            self.bind()

    def test_build_failure_or_duplicate_completion_is_not_evidence(self):
        self.rows[-1]["success"] = False
        with self.assertRaises(ValueError):
            self.bind()
        self.rows = self.artifacts(False)
        self.rows.append(copy.deepcopy(self.rows[-1]))
        with self.assertRaises(ValueError):
            self.bind()

    def test_symlink_or_external_executable_is_rejected(self):
        self.binary.unlink()
        actual = self.root / "outside-target"
        actual.write_text("#!/bin/sh\nexit 0\n")
        actual.chmod(0o755)
        self.binary.symlink_to(actual)
        with self.assertRaisesRegex(ValueError, "outside its actual Cargo target"):
            self.bind()
        self.rows[0]["executable"] = str(actual)
        self.rows[0]["filenames"] = [str(actual)]
        with self.assertRaisesRegex(ValueError, "outside its actual Cargo target"):
            self.bind()

    def test_changed_retained_binary_or_input_is_rejected(self):
        receipt = self.bind()
        self.snapshot.write_bytes(b"different executable")
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            support.admit(receipt, False)
        self.snapshot.write_bytes(self.binary.read_bytes())
        (self.repo / "codex-rs/cli/src/main_impl.rs").write_text("changed source")
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            support.admit(receipt, False)

    def test_unadmitted_native_policy_is_rejected(self):
        self.rows = self.artifacts(True)
        receipt = self.bind(True)
        with self.assertRaisesRegex(ValueError, "native compiler policy"):
            support.admit(receipt, True)
        receipt["native_policy"] = {"passed": False}
        with self.assertRaisesRegex(ValueError, "native compiler policy"):
            support.admit(receipt, True)

    def test_runtime_count_alone_cannot_replace_named_execution_checks(self):
        receipt = self.bind()
        original = self.runtime_report(receipt)
        self.assertEqual(support.runtime_report(original, receipt), len(probe.CHECKS))
        for changed in ("checks", "state_unchanged", "restart_qualified", "executable_sha256", "skipped"):
            with self.subTest(changed=changed):
                value = copy.deepcopy(original)
                value[changed] = ([{"name": "unrelated", "passed": True}] * len(probe.CHECKS)
                                  if changed == "checks" else 1 if changed == "skipped" else False)
                with self.assertRaises(ValueError):
                    support.runtime_report(value, receipt)

    def test_default_custody_replays_after_original_run_and_target_are_removed(self):
        summary, entries, transported = self.replay_fixture()
        shutil.rmtree(self.output)
        shutil.rmtree(self.target)
        support.replay(self.repo, transported, summary, entries, False)

    def test_transport_cannot_omit_executable_or_change_cargo_log(self):
        summary, entries, transported = self.replay_fixture()
        altered = dict(entries)
        altered.pop("hepta-cli/default/hepta")
        with self.assertRaisesRegex(ValueError, "absent from the verified transport"):
            support.replay(self.repo, transported, summary, altered, False)
        (transported / "logs/default-hepta-cli-build.stdout").write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "artifact log changed"):
            support.replay(self.repo, transported, summary, entries, False)

    def native_replay_fixture(self):
        self.log = self.output / "logs/native-hepta-cli-build.stdout"
        self.snapshot = self.output / "hepta-cli/native/hepta"
        self.rows = self.artifacts(True)
        built = {"name": "native-hepta-cli-build", "stdout": str(self.log), "result": self.bind(True)}
        compiler = self.root / "fixture-rustc"
        compiler.write_text("compiler identity fixture, not a compiler")
        config = self.output / "native-hepta-policy/config.json"
        config.parent.mkdir()
        config.write_text('{"fixture_only":true}')
        driver = self.repo / "hia/runtime_test_support.py"
        driver.write_text("original driver binding fixture")
        configured = {"schema": "codex.hia.unified-policy-configuration.v1", "passed": True,
            "actual_compiler_artifacts_qualified": False, "supported_modes": [0, 1],
            "mixed_policy_qualified": False, "lto_qualified": False,
            "environment": {"RUSTC_WRAPPER": str(self.repo / "hia/similar_policy.py"),
                "CODEX_HIA_SIMILAR_POLICY_CONFIG": str(config)},
            "receipt_root": str(config.parent / "compiler-receipts"),
            "compiler": runtime.cli_file_binding(compiler), "config": runtime.cli_file_binding(config),
            "source_inputs": [runtime.cli_file_binding(path) for path in
                (driver, self.repo / "hia/hepta_cli_support.py")]}
        report = self.output / "reports/native-hepta-cli-policy-configuration.json"
        report.write_text(json.dumps(configured))
        configured["report"] = runtime.cli_file_binding(report)
        artifacts = []
        for name in ("consumer.rlib", "similar.rlib"):
            path = self.target / name
            path.write_bytes(name.encode() + b": compiler metadata fixture only")
            artifacts.append(runtime.cli_file_binding(path))
        policy_log = self.output / "logs/native-hepta-cli-policy-admission.stdout"
        policy_log.write_text(json.dumps({"schema": "codex.hia.similar-policy-cache-admission.v1", "passed": True,
            "cargo_log": runtime.cli_file_binding(self.log), "consumer_artifacts": [{"policy_mode": 0,
                "actual_cargo_artifact": artifacts[0], "selected_extern": artifacts[1]}]}))
        admitted = {"name": "native-hepta-cli-policy-admission", "stdout": str(policy_log)}
        admitted["result"] = runtime.bind_native_cli_policy(admitted, built, {"result": configured}, self.snapshot)
        value = self.runtime_report(admitted["result"])
        report = self.output / "reports/native-hepta-cli-runtime.json"
        report.write_text(json.dumps(value))
        summary = {"source_root": str(self.repo), "output_root": str(self.output),
            "cargo_targets": {"native": str(self.target)}, "stages": [built, admitted,
                {"name": "native-hepta-cli-policy-configuration", "result": configured},
                {"name": "rustc", "result": runtime.cli_file_binding(compiler)},
                {"name": "native-hepta-cli-runtime", "result": {"report": str(report),
                    "sha256": runtime.digest(report), "checks": len(probe.CHECKS),
                    "entrypoint_sha256": admitted["result"]["sha256"]}}]}
        entries = {}
        for name in [*admitted["result"]["input_hashes"], value["server_log"]["path"], str(report)]:
            path = Path(name)
            if path.is_relative_to(self.output):
                entries[path.relative_to(self.output).as_posix()] = {
                    **runtime.cli_file_binding(path), "mode": path.stat().st_mode & 0o7777}
        transported = self.root / "downloaded"
        shutil.copytree(self.output, transported)
        return summary, entries, transported

    def test_native_policy_custody_is_portable_after_original_targets_are_removed(self):
        summary, entries, transported = self.native_replay_fixture()
        shutil.rmtree(self.output)
        shutil.rmtree(self.target)
        support.replay(self.repo, transported, summary, entries, True)

    def test_native_policy_cannot_drop_actual_artifact_or_change_configuration(self):
        summary, entries, transported = self.native_replay_fixture()
        altered = dict(entries)
        altered.pop(next(name for name in altered if "/policy-artifacts/" in name))
        with self.assertRaisesRegex(ValueError, "absent from the verified transport"):
            support.replay(self.repo, transported, summary, altered, True)
        (transported / "reports/native-hepta-cli-policy-configuration.json").write_text('{}')
        with self.assertRaisesRegex(ValueError, "configuration differs"):
            support.replay(self.repo, transported, summary, entries, True)

    def test_state_observation_detects_changed_root_metadata(self):
        root = self.root / "private-state"
        probe.fixture(root)
        before = probe.state_snapshot(root)
        self.assertEqual(before, probe.state_snapshot(root))
        root.chmod(0o750)
        root.chmod(0o700)
        self.assertNotEqual(before, probe.state_snapshot(root))

    def test_complete_cli_plan_requires_hepta_in_both_modes(self):
        data = {"lock": {"modules": []}, "domain_abi_modules": [], "platform_components": [],
                "owners": [{"package": "codex-cli", "modules": ["types_identity"]},
                           {"package": "codex-hepta-learning-artifacts", "modules": ["artifact_lifecycle"]}]}
        current = matrix.plan(data, "all", True, complete_consumers=True)
        for mode in matrix.MODES:
            self.assertIn(mode + "-hepta-cli-build", current["stages"])
            self.assertIn(mode + "-hepta-cli-runtime", current["reports"])
        self.assertIn("native-hepta-cli-policy-admission", current["stages"])
        incomplete = matrix.plan(data, "all", True, complete_consumers=False)
        self.assertFalse(any("hepta-cli" in name for name in incomplete["stages"]))


if __name__ == "__main__":
    unittest.main()
