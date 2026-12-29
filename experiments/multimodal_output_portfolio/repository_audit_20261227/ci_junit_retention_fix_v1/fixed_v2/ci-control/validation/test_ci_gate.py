"""Local gate-verifier regressions; these do not execute Rust tests."""

import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

import yaml


ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / ".github/scripts/hepta_cell_invocation_222d.py"
spec = importlib.util.spec_from_file_location("cell_gate", DRIVER)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
INPUT = ROOT.parent / "objective-candidate-delivery"
BINDING = json.loads((INPUT / "SOURCE_TEST_BINDING.json").read_text())
REQUIRED = BINDING["standard_gate"]["required_test_names"]
IGNORED_ROWS = json.loads((INPUT / "THIRD_GATE_OBSERVATIONS.json").read_text())["original_ignored"]
IGNORED = [r["name"] for r in IGNORED_ROWS]


class GateChecks(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="gate-verifier-")
        self.root = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)

    def report(self, mutate=None):
        document = ET.Element("testsuites")
        suite = ET.SubElement(document, "testsuite")
        for name in REQUIRED + [f"synthetic_{index}" for index in range(322)]:
            ET.SubElement(suite, "testcase", classname="synthetic", name=name)
        if mutate:
            mutate(suite)
        path = self.root / "synthetic.junit.xml"
        ET.ElementTree(document).write(path)
        return gate.junit_observation(path, REQUIRED, IGNORED)

    def test_complete_synthetic_report_is_accepted(self):
        observed = self.report()
        self.assertTrue(observed["valid"])
        self.assertEqual(observed["testcases"], 331)
        self.assertEqual(len(observed["required"]), 9)

    def test_wrong_count_missing_duplicate_and_ignored_are_rejected(self):
        mutations = {
            "wrong-count": lambda suite: suite.remove(suite[-1]),
            "missing-required": lambda suite: suite[0].set("name", "unrelated"),
            "duplicate-required": lambda suite: suite[-1].set("name", REQUIRED[0]),
            "ignored-was-counted": lambda suite: suite[-1].set("name", IGNORED[0]),
        }
        for name, mutation in mutations.items():
            with self.subTest(name=name):
                self.assertFalse(self.report(mutation)["valid"])

    def test_failure_error_and_skip_nodes_are_rejected(self):
        for tag in ("failure", "error", "skipped"):
            with self.subTest(tag=tag):
                self.assertFalse(self.report(
                    lambda suite: ET.SubElement(suite[0], tag)
                )["valid"])

    def instance(self):
        args = argparse.Namespace(
            control=self.root / "control", subject=self.root / "subject",
            candidate=INPUT, output=self.root / "output", target=self.root / "target",
        )
        args.subject.mkdir()
        args.output.mkdir()
        instance = gate.Gate(args)
        instance.report = {"status": "running", "stages": [], "errors": []}
        instance.may_write = True
        return instance

    def test_nonzero_command_preserves_exit_and_logs(self):
        instance = self.instance()
        with self.assertRaisesRegex(RuntimeError, "stage failed: synthetic-failure"):
            instance.checked("synthetic-failure", [
                sys.executable, "-c", "print('retained evidence'); raise SystemExit(7)",
            ])
        result = json.loads((instance.output / "RESULT.json").read_text())
        self.assertEqual(result["stages"][0]["exit_code"], 7)
        self.assertEqual((instance.output / "synthetic-failure.stdout.log").read_text(),
                         "retained evidence\n")

    def test_final_collection_cannot_pass_without_junit(self):
        instance = self.instance()
        instance.report["status"] = "passed"
        instance.files = {}
        (instance.subject / ".git").mkdir()
        (instance.output / "PROTECTED_BEFORE.json").write_text("{}")
        with mock.patch.object(instance, "load_inputs"), \
             mock.patch.object(instance, "capture_junit", return_value=[]), \
             mock.patch.object(gate, "protected_inventory", return_value={}), \
             mock.patch.object(gate, "git", return_value=b""):
            instance.capture()
        self.assertEqual(instance.report["status"], "failed")
        self.assertTrue(any("final JUnit evidence" in e for e in instance.report["errors"]))

    def test_failed_collection_preserves_actual_report_bytes(self):
        instance = self.instance()
        instance.report["status"] = "failed"
        instance.files, instance.required, instance.ignored = {}, REQUIRED, IGNORED_ROWS
        (instance.subject / ".git").mkdir()
        self.report(lambda suite: ET.SubElement(suite[0], "failure"))
        source = instance.target / "nextest/local/junit.xml"
        source.parent.mkdir(parents=True)
        (self.root / "synthetic.junit.xml").rename(source)
        with mock.patch.object(instance, "load_inputs"), \
             mock.patch.object(gate, "protected_inventory", return_value={}), \
             mock.patch.object(gate, "git", return_value=b""):
            instance.capture()
        self.assertEqual(instance.report["status"], "failed")
        self.assertEqual((instance.output / "test-0.junit.xml").read_bytes(), source.read_bytes())
        self.assertEqual(instance.report["junit_reports"][0]["failures"], 1)

    def test_rejected_prepare_run_and_foreign_collect_preserve_old_evidence(self):
        instance = self.instance()
        for mode in ("prepare", "run", "collect"):
            with self.subTest(mode=mode):
                owner = json.loads(json.dumps(instance.owner))
                if mode == "collect":
                    owner["github"]["GITHUB_RUN_ID"] = "another-invocation"
                gate.write_json(instance.output / "OWNER.json", owner)
                result = b'{"status":"passed","stages":[],"errors":[]}\n'
                artifacts = b"original artifact receipt\n"
                (instance.output / "RESULT.json").write_bytes(result)
                (instance.output / "ARTIFACTS.json").write_bytes(artifacts)
                args = [sys.executable, str(DRIVER), mode]
                for name in ("control", "subject", "candidate", "output", "target"):
                    args += ["--" + name, str(getattr(instance, name))]
                completed = subprocess.run(args, capture_output=True, text=True)
                self.assertEqual(completed.returncode, 1, completed.stderr)
                self.assertIn("rejected_without_writes", completed.stdout)
                self.assertEqual((instance.output / "RESULT.json").read_bytes(), result)
                self.assertEqual((instance.output / "ARTIFACTS.json").read_bytes(), artifacts)

    def test_standard_commands_and_task_only_workflow(self):
        commands = BINDING["standard_gate"]["commands"]
        self.assertEqual(gate.CLI_COMMAND, commands[0])
        self.assertEqual(gate.TEST_COMMAND, commands[1])
        text = (ROOT / ".github/workflows/hepta-cell-invocation-222d.yml").read_text()
        workflow = yaml.load(text, Loader=yaml.BaseLoader)
        self.assertEqual(workflow["on"]["push"]["branches"], ["work/cell-invocation-222d"])
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(workflow["concurrency"]["cancel-in-progress"], "false")
        job = workflow["jobs"]["standard-gate"]
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertEqual(job["timeout-minutes"], "90")
        self.assertIn(gate.BRANCH, job["if"])
        checkouts = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")]
        self.assertEqual(len(checkouts), 2)
        self.assertEqual(checkouts[1]["with"]["ref"], gate.BASE)
        self.assertEqual(checkouts[1]["with"]["path"], "subject")
        for row in checkouts:
            self.assertEqual(row["with"]["persist-credentials"], "false")
        for forbidden in ("sysctl", "secrets.", "CODEX_SANDBOX", "CARGO_NET_", "CARGO_HTTP_"):
            self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
