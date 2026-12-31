"""Run the real owner orchestrator with a process fixture; never invoke Cargo."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app_server_fixture_policy as policy
import app_server_test_support as support
from test_app_server_fixture_policy import inventory

SPEC = importlib.util.spec_from_file_location("app_routing_validate", Path(__file__).resolve().parents[1] / "validate.py")
validate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate)
ROOT = Path(__file__).resolve().parents[2]


class AppOwnerRouting(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repo"
        source = self.repo / policy.SOURCE
        source.parent.mkdir(parents=True)
        source.write_bytes((ROOT / policy.SOURCE).read_bytes())
        self.output = self.root / "output"
        self.output.mkdir()
        self.run = validate.Run(self.output)
        self.config = self.root / "nextest.toml"
        self.config.write_text('[store]\ndir = ' + json.dumps(str(self.output / "nextest")) + '\n')
        path = self.root / "inventory.json"
        path.write_text(json.dumps(inventory(False)))
        self.selection = policy.admit_inventory(self.repo, path, False)
        self.ids = self.root / "ids.json"
        self.ids.write_text(json.dumps(self.selection["selected_test_ids"]))
        self.marker = self.root / "support-fixture"
        self.marker.write_bytes(b"same-source support control")
        self.hash = hashlib.sha256(self.marker.read_bytes()).hexdigest()
        bindir = self.root / "bin"
        bindir.mkdir()
        executable = bindir / "just"
        executable.write_text("#!" + sys.executable + "\n" + r'''
import json, os, sys, tomllib, xml.etree.ElementTree as ET
from pathlib import Path
package = sys.argv[sys.argv.index("-p") + 1]
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
junit = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
junit.parent.mkdir(parents=True, exist_ok=True)
identities = json.loads(Path(os.environ["IDS"]).read_text()) if package == "codex-app-server" else [[package, "independent"]]
failed = package == "codex-app-server" and os.environ["CONTROL_MODE"] == "failure"
suite = ET.Element("testsuite", tests=str(len(identities)), failures=str(int(failed)), errors="0", skipped="0")
for index, (binary, name) in enumerate(identities):
    case = ET.SubElement(suite, "testcase", classname=binary, name=name)
    if failed and index == 0:
        ET.SubElement(case, "failure").text = "original simulated failure output"
ET.ElementTree(suite).write(junit, encoding="utf-8", xml_declaration=True)
with Path(os.environ["CAPTURE"]).open("a") as stream:
    stream.write(json.dumps({"package": package, "args": sys.argv[1:]}) + "\n")
if package == "codex-app-server":
    print("using zsh path for zsh-fork test: /fixture/zsh\n" * 4, file=sys.stderr, end="")
    print("Summary: tests run, 2 tests skipped", file=sys.stderr)
    if os.environ["CONTROL_MODE"] == "changed-support":
        Path(os.environ["MARKER"]).write_bytes(b"mutated support control")
else:
    print("Summary: 1 test run, 1 passed, 0 skipped", file=sys.stderr)
raise SystemExit(7 if failed else 0)
''')
        executable.chmod(0o755)
        self.capture = self.root / "capture.jsonl"
        self.env = {**os.environ, "PATH": str(bindir) + os.pathsep + os.environ["PATH"],
                    "CAPTURE": str(self.capture), "IDS": str(self.ids), "MARKER": str(self.marker)}
        self.rechecks = []

    def execute(self, mode):
        def prepare(run, repo, native, config, environment, dependencies):
            def check(_):
                if mode == "support-failure":
                    raise ValueError("original support prerequisite failure")
                return {"synthetic_support_control": True}
            built = run.stage("default-codex-app-server-support-build", check=check, depends=dependencies)
            return dict(environment), (*dependencies, built), {"marker": str(self.marker)}
        def selected(run, repo, package, native, config, environment, dependencies):
            if package != policy.PACKAGE:
                return None
            return run.stage("default-codex-app-server-selection", depends=dependencies,
                             check=lambda _: self.selection)
        def recheck(repo, config, environment, state, completed=False):
            self.rechecks.append(state["marker"])
            if hashlib.sha256(Path(state["marker"]).read_bytes()).hexdigest() != self.hash:
                raise ValueError("original support bytes changed")
            return {"unchanged": True}
        with patch.object(support, "prepare_support", side_effect=prepare), \
             patch.object(support, "recheck", side_effect=recheck), \
             patch.object(support, "admit_runtime", side_effect=lambda repo, config, environment, state, selection, output: recheck(repo, config, environment, state)), \
             patch.object(validate, "prepare_selection", side_effect=selected):
            validate.owner_tests(self.run, self.repo,
                                 [{"package": policy.PACKAGE}, {"package": "codex-independent"}],
                                 False, self.config, {**self.env, "CONTROL_MODE": mode}, ())
        return {row["name"]: row for row in self.run.summary["stages"]}

    def test_support_failure_blocks_only_app_and_does_not_run_its_process(self):
        stages = self.execute("support-failure")
        self.assertEqual(stages["default-codex-app-server"]["status"], "blocked")
        self.assertEqual(stages["default-codex-independent"]["status"], "passed")
        calls = [json.loads(line) for line in self.capture.read_text().splitlines()]
        self.assertEqual([row["package"] for row in calls], ["codex-independent"])
        self.assertEqual(self.rechecks, [])
        self.assertEqual(self.run.finish(), 1)

    def test_test_failure_keeps_original_junit_and_still_rechecks_support(self):
        stages = self.execute("failure")
        app = stages["default-codex-app-server"]
        self.assertEqual((app["returncode"], app["status"]), (7, "failed"))
        self.assertEqual(stages["default-codex-app-server-support-posthash"]["status"], "passed")
        self.assertEqual(stages["default-codex-independent"]["status"], "passed")
        self.assertEqual(len(self.rechecks), 2)
        self.assertIn("original simulated failure output",
                      (self.output / "reports/default-codex-app-server.xml").read_text())
        self.assertIn("2 tests skipped", Path(app["stderr"]).read_text())
        self.assertEqual(self.run.finish(), 1)

    def test_passing_tests_cannot_hide_changed_support_bytes(self):
        stages = self.execute("changed-support")
        self.assertEqual(stages["default-codex-app-server"]["status"], "passed")
        self.assertEqual(stages["default-codex-app-server-support-posthash"]["status"], "failed")
        self.assertEqual(self.run.finish(), 1)
        call = json.loads(self.capture.read_text().splitlines()[0])
        args = call["args"]
        self.assertEqual(args[args.index("--retries") + 1], "0")
        self.assertEqual(args[args.index("--test-threads") + 1], "1")
        self.assertIn("--run-ignored", args)


if __name__ == "__main__":
    unittest.main()
