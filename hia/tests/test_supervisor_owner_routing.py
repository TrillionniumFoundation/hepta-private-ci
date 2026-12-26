"""Exercise the Supervisor CI dependency chain with an explicit fake just process."""

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import test_validate as fixture
import supervisor_fixture_policy as policy


class SupervisorOwnerRoutingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="supervisor-owner-route-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        source = self.repo / policy.SOURCE
        source.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).resolve().parents[2] / policy.SOURCE, source)
        self.output = self.root / "output"
        self.output.mkdir()
        self.run = fixture.validate.Run(self.output)
        self.config = self.root / "nextest.toml"
        self.config.write_text("[store]\ndir = " + json.dumps(str(self.output / "nextest")) + "\n")
        self.inventory = self.root / "inventory.json"
        self.inventory.write_text(json.dumps({
            "test-count": 4, "rust-suites": {policy.BINARY: {
                "binary-id": policy.BINARY, "package-name": policy.PACKAGE, "status": "listed",
                "testcases": {
                    policy.WORKER: {"kind": "test", "ignored": True,
                                    "filter-match": {"status": "matches"}},
                    **{name: {"kind": "test", "ignored": False,
                              "filter-match": {"status": "matches"}}
                       for name in (*policy.PARENTS, "ordinary_case")},
                }}}}))
        binary = self.root / "bin"
        binary.mkdir()
        executable = binary / "just"
        executable.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys, tomllib
from pathlib import Path
import xml.etree.ElementTree as ET
package = sys.argv[sys.argv.index("-p") + 1]
supervisor = package == "codex-hepta-supervisor"
names = json.loads(os.environ["FIXTURE_CASES"]) if supervisor else ["ordinary_owner_case"]
failure = supervisor and os.environ.get("FIXTURE_FAIL_TEST") == "1"
suite = ET.Element("testsuite", tests=str(len(names)), failures=str(int(failure)), errors="0", skipped="0")
for index, name in enumerate(names):
    case = ET.SubElement(suite, "testcase", classname=package + "::paired_process_product", name=name)
    if failure and index == 0:
        ET.SubElement(case, "failure").text = "explicit synthetic CI routing failure"
configuration = Path(sys.argv[sys.argv.index("--config-file") + 1])
report = Path(tomllib.loads(configuration.read_text())["store"]["dir"]) / "local/junit.xml"
report.parent.mkdir(parents=True, exist_ok=True)
ET.ElementTree(suite).write(report)
with Path(os.environ["CAPTURE"]).open("a") as target:
    target.write(json.dumps({"package": package, "arguments": sys.argv[1:]}) + "\n")
print(f"Starting {len(names)} tests ({int(supervisor)} test skipped)", file=sys.stderr)
print(f"Summary: {len(names)} tests run, {len(names)-int(failure)} passed, {int(failure)} failed, {int(supervisor)} skipped", file=sys.stderr)
raise SystemExit(int(failure))
''')
        executable.chmod(0o700)
        self.environment = {
            **os.environ, "PATH": str(binary) + os.pathsep + os.environ["PATH"],
            "CAPTURE": str(self.root / "invocations.jsonl"),
            "FIXTURE_CASES": json.dumps([*policy.PARENTS, "ordinary_case"])}
        self.fail_support = False
        self.posthash_failure = False
        self.rechecks = []

    def support(self, run, repo, native, config, env, dependencies):
        self.assertEqual((repo, config), (self.repo, self.config))
        ready = run.stage("synthetic-support-ready", depends=dependencies,
                          check=lambda _: {"explicit_unit_fixture": True})
        def build(_):
            if self.fail_support:
                raise ValueError("explicit synthetic support failure")
            return {"explicit_unit_fixture": True}
        built = run.stage("synthetic-support-build", depends=(ready,), check=build)
        return env, dependencies + (ready, built), {"explicit_unit_fixture": True}

    def selection(self, run, repo, package, native, config, env, dependencies):
        if package != policy.PACKAGE:
            return None
        return run.stage("synthetic-inventory", depends=dependencies,
                         check=lambda _: policy.admit_inventory(repo, self.inventory))

    def recheck(self, repo, config, env, state):
        self.assertEqual(state, {"explicit_unit_fixture": True})
        self.rechecks.append((repo, config))
        if self.posthash_failure and len(self.rechecks) == 2:
            raise ValueError("explicit synthetic changed support bytes")
        return {"explicit_unit_fixture": True}

    def execute(self):
        with patch.object(fixture.validate.supervisor_test_support, "prepare_support", self.support), \
             patch.object(fixture.validate.supervisor_test_support, "recheck", self.recheck), \
             patch.object(fixture.validate, "prepare_selection", self.selection):
            fixture.validate.owner_tests(self.run, self.repo,
                [{"package": policy.PACKAGE}, {"package": "codex-unrelated"}],
                True, self.config, self.environment, ())
        return {stage["name"]: stage for stage in self.run.summary["stages"]}

    def test_failed_support_blocks_only_its_owner_and_next_owner_continues(self):
        self.fail_support = True
        stages = self.execute()
        owner = "native-" + policy.PACKAGE
        self.assertEqual((stages["synthetic-support-build"]["status"],
                          stages[owner]["status"], stages["native-codex-unrelated"]["status"]),
                         ("failed", "blocked", "passed"))
        self.assertEqual(stages[owner + "-support-posthash"]["status"], "blocked")
        self.assertEqual(self.rechecks, [])
        calls = [json.loads(line) for line in (self.root / "invocations.jsonl").read_text().splitlines()]
        self.assertEqual([call["package"] for call in calls], ["codex-unrelated"])
        self.assertEqual(self.run.finish(), 1)

    def test_real_failing_just_process_retains_junit_and_runs_independent_posthash(self):
        self.environment["FIXTURE_FAIL_TEST"] = "1"
        stages = self.execute()
        owner = "native-" + policy.PACKAGE
        self.assertEqual((stages[owner]["returncode"], stages[owner]["status"],
                          stages[owner + "-support-posthash"]["status"],
                          stages["native-codex-unrelated"]["status"]),
                         (1, "failed", "passed", "passed"))
        self.assertEqual(len(self.rechecks), 2)
        saved = self.output / "reports" / (owner + ".xml")
        self.assertIsNotNone(ET.parse(saved).getroot().find(".//failure"))
        self.assertEqual(self.run.finish(), 1)

    def test_changed_support_after_passing_test_is_an_independent_failure(self):
        self.posthash_failure = True
        stages = self.execute()
        owner = "native-" + policy.PACKAGE
        self.assertEqual((stages[owner]["status"], stages[owner + "-support-posthash"]["status"]),
                         ("passed", "failed"))
        self.assertTrue((self.output / "reports" / (owner + ".xml")).is_file())
        self.assertEqual(self.run.finish(), 1)


if __name__ == "__main__":
    unittest.main()
