"""Exercise memory setup failures and configuration drift with real child processes."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
SPEC = importlib.util.spec_from_file_location(
    "hia_memory_owner_validation", Path(__file__).resolve().parents[1] / "validate.py")
validate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate)

PACKAGE = "codex-hepta-memory"
INDEPENDENT = "codex-independent"


class MemoryOwnerRuntimeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-memory-owner-runtime-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        (self.repo / "codex-rs").mkdir(parents=True)
        self.output = self.root / "evidence"
        self.output.mkdir()
        self.run = validate.Run(self.output)
        self.config = self.output / "nextest.toml"
        self.config.write_text(
            "[store]\ndir=" + json.dumps(str(self.output / "nextest")) + "\n"
            '[profile.default]\nretries=1\n'
            '[profile.local]\ninherits="default"\n'
            '[profile.local.junit]\npath="junit.xml"\n')
        binary = self.root / "bin"
        binary.mkdir()
        executable = binary / "just"
        executable.write_text("#!" + sys.executable + "\n" + r'''
import hashlib
import json
import os
from pathlib import Path
import sys
import tomllib
import xml.etree.ElementTree as ET

package = sys.argv[sys.argv.index("-p") + 1]
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
settings = tomllib.loads(config.read_text())
junit = Path(settings["store"]["dir"]) / "local/junit.xml"
junit.parent.mkdir(parents=True, exist_ok=True)
suite = ET.Element("testsuite", tests="1", failures="0", errors="0", skipped="0")
ET.SubElement(suite, "testcase", classname=package, name="orchestration_process_ran")
ET.ElementTree(suite).write(junit)
with Path(os.environ["HIA_TEST_CAPTURE"]).open("a") as capture:
    capture.write(json.dumps({
        "package": package, "args": sys.argv[1:], "config": str(config),
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "target": os.environ["CARGO_TARGET_DIR"],
        "native": os.environ.get("CODEX_HIA_NATIVE_LIB_DIR"),
        "history_override": os.environ.get("HEPTA_KG_HISTORY_CORRECTIONS"),
        "worker_mode": os.environ.get("HEPTA_MEMORY_PROCESS_SOAK_MODE"),
        "evidence_root": os.environ.get("HEPTA_MEMORY_CRASH_EVIDENCE_ROOT"),
    }) + "\n")
if package == "codex-hepta-memory" and os.environ.get("HIA_TEST_MUTATE_CONFIG") == "1":
    config.write_text(config.read_text() + "\n# changed during the consumer process\n")
print("Summary: 1 test run, 1 passed, 0 skipped", file=sys.stderr)
''')
        executable.chmod(0o755)
        self.capture = self.root / "executed.jsonl"
        self.environment = {
            **os.environ, "PATH": str(binary) + os.pathsep + os.environ["PATH"],
            "HIA_TEST_CAPTURE": str(self.capture), "HIA_TEST_MUTATE_CONFIG": "0",
            "TMPDIR": str(self.output / "tmp"), "PYTHONDONTWRITEBYTECODE": "1",
            "CODEX_HIA_NATIVE_LIB_DIR": str(self.root / "native"),
            "HEPTA_KG_HISTORY_CORRECTIONS": "1", "HEPTA_MEMORY_PROCESS_SOAK_MODE": "inherited",
        }

    def records(self):
        return [json.loads(line) for line in self.capture.read_text().splitlines()]

    def stage(self, name):
        return next(item for item in self.run.summary["stages"] if item["name"] == name)

    def owners(self, native=False, selection=None):
        # Inventory admission has its own source-bound tests. Only replace that
        # step here; configuration setup, subprocess execution and JUnit admission
        # all use the real orchestration code without starting Cargo.
        with patch.object(validate, "prepare_selection", side_effect=selection, return_value=None):
            validate.owner_tests(self.run, self.repo,
                                 [{"package": PACKAGE}, {"package": INDEPENDENT}],
                                 native, self.config, self.environment, ())

    def test_existing_memory_evidence_directory_does_not_stop_another_owner(self):
        (self.output / "reports/memory-crash/default").mkdir(parents=True)
        self.owners()
        environment = self.stage("default-" + PACKAGE + "-fixture-environment")
        self.assertEqual(environment["status"], "failed")
        self.assertIn("FileExistsError", environment["error"])
        self.assertEqual(self.stage("default-" + PACKAGE)["status"], "blocked")
        self.assertEqual(self.stage("default-" + INDEPENDENT)["status"], "passed")
        self.assertEqual([row["package"] for row in self.records()], [INDEPENDENT])
        self.assertFalse((self.output / ("reports/default-" + PACKAGE + ".xml")).exists())
        self.assertEqual(self.run.finish(), 1)

    def test_config_changed_by_consumer_keeps_junit_but_rejects_that_owner(self):
        self.environment["HIA_TEST_MUTATE_CONFIG"] = "1"
        original_sha = validate.sha(self.config)
        self.owners()
        memory = self.stage("default-" + PACKAGE)
        self.assertEqual((memory["returncode"], memory["status"]), (0, "failed"))
        self.assertIn("memory nextest configuration changed", memory["error"])
        saved = self.output / ("reports/default-" + PACKAGE + ".xml")
        self.assertEqual(len(list(ET.parse(saved).getroot().iter("testcase"))), 1)
        self.assertEqual(self.stage("default-" + INDEPENDENT)["status"], "passed")
        self.assertEqual([row["package"] for row in self.records()], [PACKAGE, INDEPENDENT])
        self.assertEqual(validate.sha(self.config), original_sha)
        memory_config = self.output / "default-memory-nextest.toml"
        self.assertNotEqual(self.run.summary["external_configuration_hashes"][str(memory_config)],
                            validate.sha(memory_config))
        self.assertEqual(self.run.finish(), 1)

    def test_config_changed_after_selection_blocks_execution_and_keeps_other_owner(self):
        def change_after_selection(run, repo, package, native, config, environment, dependencies):
            if package == PACKAGE:
                config.write_text(config.read_text() + "\n# changed after selection\n")
            return None

        self.owners(selection=change_after_selection)
        admission = self.stage("default-" + PACKAGE + "-configuration-admission")
        self.assertEqual(admission["status"], "failed")
        self.assertIn("memory nextest configuration changed", admission["error"])
        self.assertEqual(self.stage("default-" + PACKAGE)["status"], "blocked")
        self.assertEqual(self.stage("default-" + INDEPENDENT)["status"], "passed")
        self.assertEqual([row["package"] for row in self.records()], [INDEPENDENT])
        self.assertFalse((self.output / ("reports/default-" + PACKAGE + ".xml")).exists())
        self.assertEqual(self.run.finish(), 1)

    def test_both_modes_keep_bound_configs_and_clean_memory_fixture_environment(self):
        original_environment = dict(self.environment)
        for native in (False, True):
            self.owners(native=native)
        observed = self.records()
        self.assertEqual([row["package"] for row in observed], [PACKAGE, INDEPENDENT] * 2)
        for mode, native, row in (("default", False, observed[0]), ("native", True, observed[2])):
            config = self.output / (mode + "-memory-nextest.toml")
            expected_sha = self.run.summary["external_configuration_hashes"][str(config)]
            self.assertEqual((row["config"], row["config_sha256"]), (str(config), expected_sha))
            self.assertEqual(validate.sha(config), expected_sha)
            self.assertEqual(row["target"], self.run.summary["cargo_targets"][mode])
            self.assertEqual(row["native"], self.environment["CODEX_HIA_NATIVE_LIB_DIR"] if native else None)
            self.assertIsNone(row["history_override"])
            self.assertIsNone(row["worker_mode"])
            self.assertEqual(row["evidence_root"], str(self.output / "reports/memory-crash" / mode))
            self.assertEqual(self.stage(mode + "-" + PACKAGE)["result"]["tests"], 1)
        self.assertEqual(self.environment, original_environment)
        self.assertEqual(self.run.finish(), 0)


if __name__ == "__main__":
    unittest.main()
