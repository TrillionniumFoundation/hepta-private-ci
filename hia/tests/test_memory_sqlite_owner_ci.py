"""Real controller subprocesses; synthetic inputs are never native qualification."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import memory_sqlite_owner_ci as G
import validation_matrix as MATRIX
import validate as V

ROOT = Path(__file__).resolve().parents[2]


class OwnerControllerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-memory-v6-controller-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "repo"
        (self.repo / "codex-rs").mkdir(parents=True)
        fixture = self.repo / G.M.ORIGINAL_INVENTORY
        fixture.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / G.M.ORIGINAL_INVENTORY, fixture)
        self.output = self.root / "evidence"
        self.output.mkdir()
        self.run = V.Run(self.output)
        self.run.summary.update(output_root=str(self.output), source_root=str(self.repo))
        self.config = self.output / "nextest.toml"
        self.config.write_text(
            "[store]\ndir=" + json.dumps(str(self.output / "nextest")) + "\n"
            '[profile.default]\nretries=1\n'
            '[profile.local]\ninherits="default"\n'
            '[profile.local.junit]\npath="junit.xml"\n')
        cases = {name: {"kind": "test", "ignored": ignored, "filter-match": {"status": "matches"}}
                 for (_, name), ignored in G.M.original_inventory(self.repo).items()}
        for name in G.M.PARENTS:
            cases[name] = {"kind": "test", "ignored": True, "filter-match": {"status": "matches"}}
        for name in G.M.HELPERS:
            cases[name] = {"kind": "test", "ignored": name in G.M.IGNORED_HELPERS,
                           "filter-match": {"status": "matches"}}
        for _, name in G.required_ids():
            cases[name] = {"kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
        self.inventory = {
            "test-count": len(cases), "rust-suites": {G.PACKAGE: {
                "binary-id": G.PACKAGE, "package-name": G.PACKAGE, "status": "listed", "testcases": cases}}}
        self.inventory_path = self.root / "controller-inventory.json"
        self.inventory_path.write_text(json.dumps(self.inventory))
        self.receipt = self.output / G.V6.ROOT / G.RECEIPT
        self.receipt.parent.mkdir(parents=True)
        self.receipt.write_text('{"controller_only":true}\n')
        self.bound = {"members": {G.RECEIPT: G.C.identity(self.receipt)}}
        binary = self.root / "bin"
        binary.mkdir()
        script = "#!" + sys.executable + "\n" + r'''
import hashlib, json, os, sys, tomllib
from pathlib import Path
import xml.etree.ElementTree as ET
kind = Path(sys.argv[0]).name
inventory = json.loads(Path(os.environ["HIA_CONTROLLER_INVENTORY"]).read_text())
with Path(os.environ["HIA_CONTROLLER_CAPTURE"]).open("a") as stream:
    stream.write(json.dumps({"kind": kind, "argv": sys.argv[1:], "environment": {
        key: os.environ.get(key) for key in (
            "HIA_SQLITE_DURABLE_SESSION_V6_PACKAGE", "HIA_SQLITE_ERROR_CAPTURE_INPUTS",
            "HIA_SQLITE_ERROR_CAPTURE_INPUTS_SHA256", "CODEX_HIA_NATIVE_LIB_DIR",
            "CARGO_TARGET_DIR", "HEPTA_MEMORY_CRASH_EVIDENCE_ROOT",
            "HEPTA_KG_HISTORY_CORRECTIONS", "HEPTA_MEMORY_PROCESS_SOAK_MODE")}}) + "\n")
if kind == "cargo":
    print(json.dumps(inventory))
    raise SystemExit(0)
config = Path(sys.argv[sys.argv.index("--config-file") + 1])
junit = Path(tomllib.loads(config.read_text())["store"]["dir"]) / "local/junit.xml"
junit.parent.mkdir(parents=True, exist_ok=True)
helpers = json.loads(os.environ["HIA_CONTROLLER_HELPERS"])
selected = [(binary, name) for binary, suite in inventory["rust-suites"].items()
            for name in sorted(suite["testcases"]) if name not in helpers]
failed = os.environ.get("HIA_CONTROLLER_FAIL") == "1"
suite = ET.Element("testsuite", tests=str(len(selected)), failures=str(int(failed)), errors="0", skipped="0")
for index, (binary, name) in enumerate(selected):
    case = ET.SubElement(suite, "testcase", classname=binary, name=name)
    if failed and index == 0:
        ET.SubElement(case, "failure", message="controller failure retained")
ET.ElementTree(suite).write(junit)
if os.environ.get("HIA_CONTROLLER_MUTATE_CONFIG") == "1":
    config.write_text(config.read_text() + "\n# consumer changed configuration\n")
if os.environ.get("HIA_CONTROLLER_MUTATE_RECEIPT") == "1":
    Path(os.environ["HIA_SQLITE_ERROR_CAPTURE_INPUTS"]).write_text("changed receipt\n")
print(f"Summary: {len(selected)} tests run, {len(selected) - int(failed)} passed, 3 skipped", file=sys.stderr)
raise SystemExit(3 if failed else 0)
'''
        for name in ("cargo", "just"):
            executable = binary / name
            executable.write_text(script)
            executable.chmod(0o755)
        self.capture = self.root / "commands.jsonl"
        self.env = {
            **os.environ, "PATH": str(binary) + os.pathsep + os.environ["PATH"],
            "PYTHONDONTWRITEBYTECODE": "1", "HIA_CONTROLLER_INVENTORY": str(self.inventory_path),
            "HIA_CONTROLLER_CAPTURE": str(self.capture), "HIA_CONTROLLER_HELPERS": json.dumps(list(G.M.HELPERS)),
            G.V6.ENVIRONMENT: str(self.output / G.V6.ROOT / "package"),
            "CODEX_HIA_NATIVE_LIB_DIR": str(self.output / "native"),
            "HEPTA_KG_HISTORY_CORRECTIONS": "1", "HEPTA_MEMORY_PROCESS_SOAK_MODE": "inherited",
        }

    def execute(self):
        # This test replaces only unavailable native-provider and ELF capture
        # inputs. Configuration, policy inventory, subprocess routing, exact
        # JUnit admission, failure propagation and receipt posthash are real.
        bundle = {"executables": [], "non_test_binaries": [], "non_test_binary_count": 0,
                  "all_non_test_binaries_retained": True}
        with patch.object(G.V6, "recheck", return_value={"controller_only": True}), \
                patch.object(G.V6, "recorded", return_value=self.bound), \
                patch.object(G.M, "admit_sources", return_value=G.M.SOURCES), \
                patch.object(G.C, "capture", return_value=bundle), \
                contextlib.redirect_stdout(io.StringIO()):
            G.owner_tests(self.run, self.repo, self.config, self.env, (), V.owner_command, V.junit_result)

    def stage(self, suffix=""):
        return next(row for row in self.run.summary["stages"] if row["name"] == G.RUNTIME + suffix)

    def records(self):
        return [json.loads(line) for line in self.capture.read_text().splitlines()]

    def replace_case(self, name):
        cases = self.inventory["rust-suites"][G.PACKAGE]["testcases"]
        del cases[name]
        cases["controller_unrelated_replacement"] = {
            "kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
        self.inventory_path.write_text(json.dumps(self.inventory))

    def test_executes_complete_policy_and_both_features_with_bound_v6_receipt(self):
        self.execute()
        self.assertEqual(self.run.finish(), 0)
        records = self.records()
        self.assertEqual([row["kind"] for row in records], ["cargo", "just"])
        for row in records:
            features = [row["argv"][i + 1] for i, value in enumerate(row["argv"]) if value == "--features"]
            self.assertEqual(features, [G.PACKAGE + "/hia-native", G.FEATURE])
            self.assertIsNone(row["environment"]["HEPTA_KG_HISTORY_CORRECTIONS"])
            self.assertIsNone(row["environment"]["HEPTA_MEMORY_PROCESS_SOAK_MODE"])
            self.assertEqual(row["environment"][G.INPUTS_ENV], str(self.receipt))
            self.assertEqual(row["environment"][G.INPUTS_SHA_ENV], G.C.sha(self.receipt))
        self.assertEqual(records[1]["argv"], G.test_command(
            self.output / (G.RUNTIME + "-memory-nextest.toml"), V.owner_command)[1:])
        configured = tomllib.loads((self.output / (G.RUNTIME + "-memory-nextest.toml")).read_text())
        self.assertEqual(len(configured["profile"]["local"]["overrides"]), len(G.M.PARENTS))
        selected = self.stage("-compiled-custody")["result"]["selection"]["selected_test_ids"]
        xml = self.output / "reports" / (G.RUNTIME + ".xml")
        actual = sorted([case.get("classname"), case.get("name")] for case in ET.parse(xml).iter("testcase"))
        self.assertEqual(actual, selected)
        self.assertTrue(set(map(tuple, G.required_ids())) <= set(map(tuple, actual)))
        self.assertTrue(all([G.PACKAGE, name] in actual for name in G.M.PARENTS))
        self.assertTrue(all([G.PACKAGE, name] not in actual for name in G.M.HELPERS))

    def test_same_count_with_missing_owner_identity_blocks_execution(self):
        self.replace_case(G.required_ids()[0][1])
        self.execute()
        self.assertEqual(self.stage("-compiled-custody")["status"], "failed")
        self.assertEqual(self.stage()["status"], "blocked")
        self.assertEqual([row["kind"] for row in self.records()], ["cargo"])

    def test_same_count_with_missing_original_parent_blocks_execution(self):
        self.replace_case(G.M.PARENTS[0])
        self.execute()
        self.assertEqual(self.stage("-compiled-custody")["status"], "failed")
        self.assertEqual(self.stage()["status"], "blocked")

    def test_failed_consumer_keeps_fresh_junit_and_is_not_a_pass(self):
        self.env["HIA_CONTROLLER_FAIL"] = "1"
        self.execute()
        self.assertEqual((self.stage()["status"], self.stage()["returncode"]), ("failed", 3))
        xml = self.output / "reports" / (G.RUNTIME + ".xml")
        self.assertEqual(len(list(ET.parse(xml).iter("failure"))), 1)
        self.assertEqual(self.stage("-posthash")["status"], "passed")
        self.assertEqual(self.run.finish(), 1)

    def test_configuration_changed_by_consumer_rejects_successful_exit(self):
        self.env["HIA_CONTROLLER_MUTATE_CONFIG"] = "1"
        self.execute()
        self.assertEqual((self.stage()["status"], self.stage()["returncode"]), ("failed", 0))
        self.assertEqual(self.stage("-posthash")["status"], "failed")

    def test_runtime_receipt_changed_by_consumer_fails_posthash(self):
        self.env["HIA_CONTROLLER_MUTATE_RECEIPT"] = "1"
        self.execute()
        self.assertEqual(self.stage()["returncode"], 0)
        self.assertEqual(self.stage("-posthash")["status"], "failed")
        self.assertEqual(self.run.finish(), 1)

    def test_unadmitted_runtime_receipt_blocks_both_cargo_and_tests(self):
        self.receipt.write_text("not the admitted controller receipt\n")
        self.execute()
        self.assertEqual(self.stage("-fixture-environment")["status"], "failed")
        self.assertEqual(self.stage("-compiled-custody")["status"], "blocked")
        self.assertEqual(self.stage()["status"], "blocked")
        self.assertFalse(self.capture.exists())

    def test_relocated_evidence_replays_identities_and_rejects_check_only_command(self):
        self.execute()
        downloaded = self.root / "downloaded"
        shutil.copytree(self.output, downloaded)
        with patch.object(G.V6, "recorded", return_value=self.bound), \
                patch.object(G.M, "admit_sources", return_value=G.M.SOURCES):
            selected = G.replay(self.repo, downloaded, self.run.summary, V.owner_command)
            self.assertEqual(selected["selected_test_ids"],
                             self.stage("-compiled-custody")["result"]["selection"]["selected_test_ids"])
            self.stage()["command"] = ["cargo", "check", "--features", G.FEATURE]
            with self.assertRaisesRegex(ValueError, "execution command"):
                G.replay(self.repo, downloaded, self.run.summary, V.owner_command)

    def test_matrix_requires_runtime_only_in_native_mode_with_v6_provider(self):
        data = {"owners": [{"package": G.PACKAGE}], "platform_components": [],
                "domain_abi_modules": [], "lock": {"modules": []},
                "sqlite_durable_session_v6": True, "memory_sqlite_owner": True}
        native = MATRIX.plan(data, "native", True)
        self.assertIn(G.RUNTIME, native["junit"])
        self.assertTrue(all(G.RUNTIME + suffix in native["stages"] for suffix in G.SUFFIXES))
        self.assertNotIn(G.RUNTIME, MATRIX.plan(data, "default", True)["junit"])
        data["sqlite_durable_session_v6"] = False
        with self.assertRaises(ValueError):
            MATRIX.plan(data, "native", True)


if __name__ == "__main__":
    unittest.main()
