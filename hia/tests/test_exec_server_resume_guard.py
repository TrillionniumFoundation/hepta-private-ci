"""Synthetic controller controls: real Git/files/processes, no Rust qualification."""
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exec_server_resume_guard as G
import qualification_custody as C
import qualification_transport as T
import validate
import validation_matrix as M


class ResumeGuardControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="exec-guard-control-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.original = b"// initial guard remains\nself.require_session_attached()?;\n" + G.BEFORE + b"\n"
        self.profile = b'[profile.default]\nslow-timeout={period="30s",terminate-after=2}\nretries=1\n[profile.local]\ninherits="default"\n'
        for relative, data in ((G.HANDLER, self.original), (G.FIXTURE, b"// original fixture bytes\n"),
                               (G.PROFILE, self.profile)):
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        def git(*args):
            subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)
        git("init", "-q")
        git("add", ".")
        git("-c", "user.name=Guard fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
        self.output = self.root / "evidence"
        self.output.mkdir()
        self.run = validate.Run(self.output)
        self.run.summary["output_root"] = str(self.output)
        self.run.summary["source_root"] = str(self.repo)
        C.archive_source(self.run, self.repo)
        self.target = self.root / "positive-target"
        self.target.mkdir()
        self.run.summary["cargo_targets"]["default"] = str(self.target)
        self.config = self.output / "nextest.toml"
        self.config.write_bytes(self.profile + ('\n[store]\ndir=' + json.dumps(str(self.root / "positive-store")) + '\n').encode())
        self.bin = self.root / "tools"
        self.bin.mkdir()
        self.environment = {**os.environ, "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
                            "PYTHONDONTWRITEBYTECODE": "1"}
        self.environment.pop("CODEX_HIA_NATIVE_LIB_DIR", None)
        self.make_tools()
        self.positive_setup()

    def inventory(self, target):
        binary = target / "control-elf"
        binary.write_bytes(b"\x7fELFsynthetic controller bytes")
        binary.chmod(0o755)
        return {"test-count": 1, "rust-build-meta": {"target-directory": str(target), "non-test-binaries": {}},
                "rust-suites": {G.PACKAGE: {"binary-id": G.PACKAGE, "package-name": G.PACKAGE,
                    "binary-path": str(binary), "status": "listed", "testcases": {
                        G.CASE: {"kind": "test", "ignored": False, "filter-match": {"status": "matches"}}}}}}

    def positive_setup(self):
        prefix = "default-" + G.PACKAGE
        path = self.output / "logs/positive.stdout"
        path.write_text(json.dumps(self.inventory(self.target)))
        C.configure(self.run, self.target)
        bundle = C.preserve_binaries(path, G.PACKAGE, "positive")
        self.run.summary["preserved_bundles"].append(bundle)
        junit = self.output / "reports/positive.xml"
        junit.write_text('<testsuites><testsuite tests="1"><testcase classname="' + G.PACKAGE +
                         '" name="' + G.CASE + '"/></testsuite></testsuites>')
        self.full = {"name": prefix + "-inventory", "status": "passed", "stdout": str(path),
                     "result": {"record": C.identity(path)}}
        self.positive = {"name": prefix, "status": "passed", "result": {"junit": C.identity(junit)}}
        self.retained = {"name": prefix + "-compiled-custody", "status": "passed",
                         "result": {"compiled_test_ids": [[G.PACKAGE, G.CASE]], "preserved": bundle}}
        self.post = {"name": prefix + "-binary-posthash", "status": "passed"}
        self.run.summary["stages"].extend([self.full, self.positive, self.retained, self.post])

    def make_tools(self):
        cargo = self.bin / "cargo"
        cargo.write_text("#!" + sys.executable + "\n" +
            "import json,os,sys\nfrom pathlib import Path\n" +
            "if sys.argv[1]=='metadata': print('{}');sys.exit(0)\n" +
            "assert sys.argv[1:3]==['nextest','list']\n" +
            "p=Path(os.environ['CARGO_TARGET_DIR']);b=p/'control-elf'\n" +
            "b.write_bytes(b'\\x7fELFsynthetic negative controller');b.chmod(0o755)\n" +
            "v={'test-count':1,'rust-build-meta':{'target-directory':str(p),'non-test-binaries':{}}," +
            "'rust-suites':{" + repr(G.PACKAGE) + ":{'binary-id':" + repr(G.PACKAGE) +
            ",'package-name':" + repr(G.PACKAGE) + ",'binary-path':str(b),'status':'listed'," +
            "'testcases':{" + repr(G.CASE) + ":{'kind':'test','ignored':False,'filter-match':{'status':'matches'}}}}}}\n" +
            "print(json.dumps(v))\n")
        cargo.chmod(0o755)
        just = self.bin / "just"
        just.write_text("#!" + sys.executable + "\n" +
            "import os,sys,tomllib\nfrom pathlib import Path\nimport xml.etree.ElementTree as E\n" +
            "c=tomllib.loads(Path(sys.argv[sys.argv.index('--config-file')+1]).read_text())\n" +
            "p=Path(c['store']['dir'])/'local/junit.xml';p.parent.mkdir(parents=True)\n" +
            "r=E.Element('testsuites');s=E.SubElement(r,'testsuite',tests='1',failures='1',errors='0',skipped='0')\n" +
            "t=E.SubElement(s,'testcase',classname=" + repr(G.PACKAGE) + ",name=" + repr(G.CASE) + ")\n" +
            "f=E.SubElement(t,'failure',type='test failure')\n" +
            "f.text=os.environ.get('GUARD_STIMULUS','evicted long-poll read should fail: ReadResponse { status: ready }')\n" +
            "p.write_bytes(E.tostring(r));sys.exit(int(os.environ.get('GUARD_EXIT','100')))\n")
        just.chmod(0o755)

    def execute(self):
        return G.run_stage(self.run, self.repo, self.config, self.environment,
                           self.full, self.positive, self.post, self.retained)

    def test_real_private_git_controller_restores_and_replays_expected_failure(self):
        previous = C.TARGET, C.OUT
        stage = self.execute()
        self.assertEqual(stage["status"], "passed", stage)
        value = stage["result"]
        self.assertEqual((C.TARGET, C.OUT), previous)
        self.assertEqual((self.repo / G.HANDLER).read_bytes(), self.original)
        self.assertEqual((Path(value["private_source"]) / G.HANDLER).read_bytes(), self.original)
        self.assertEqual(value["execution"]["subprocess_exit"], 100)
        archived = T.freeze(self.run)
        self.assertEqual(G.replay(self.repo, self.output, self.run.summary, archived["entries"], stage),
                         value["execution"])

    def test_shallow_git_checkout_can_prepare_a_separate_private_control(self):
        shallow = self.root / "shallow"
        subprocess.run(["git", "clone", "--quiet", "--depth", "1", self.repo.as_uri(), str(shallow)],
                       check=True, capture_output=True)
        self.assertTrue((shallow / ".git/shallow").is_file())
        self.repo = shallow
        self.run.summary["source_root"] = str(shallow)
        stage = self.execute()
        self.assertEqual(stage["status"], "passed", stage)
        self.assertTrue(stage["result"]["private_source_restored"])

    def test_wrong_failure_keeps_original_junit_and_restores_both_sources(self):
        self.environment["GUARD_STIMULUS"] = "an evicted read must finish: timed out"
        stage = self.execute()
        self.assertEqual(stage["status"], "failed")
        value = stage["result"]
        self.assertTrue(Path(value["junit"]["path"]).is_file())
        self.assertEqual(set(value["seals"]), {"pretest", "completion"})
        self.assertTrue(value["private_source_restored"])
        self.assertEqual((self.repo / G.HANDLER).read_bytes(), self.original)
        self.assertNotIn("execution", value)

    def test_compilation_or_unknown_exit_is_not_a_guard_counterexample(self):
        self.environment["GUARD_EXIT"] = "101"
        stage = self.execute()
        self.assertEqual(stage["status"], "failed")
        self.assertTrue(stage["result"]["private_source_restored"])
        self.assertTrue(Path(stage["result"]["junit"]["path"]).is_file())

    def test_failed_full_positive_or_posthash_never_launches_mutation(self):
        for failed in (self.positive, self.post, self.retained, self.full):
            with self.subTest(failed=failed["name"]), patch.object(G, "qualify") as implementation:
                failed["status"] = "failed"
                self.assertEqual(self.execute()["status"], "blocked")
                implementation.assert_not_called()
                failed["status"] = "passed"

    def test_exception_after_mutation_restores_and_keeps_original_error_logs(self):
        original_run = subprocess.run
        def execute(argv, *args, **kwargs):
            if argv[:2] == ["cargo", "metadata"]:
                raise OSError("synthetic launch refusal")
            return original_run(argv, *args, **kwargs)
        with patch.object(G.subprocess, "run", side_effect=execute):
            stage = self.execute()
        self.assertEqual(stage["status"], "failed")
        value = stage["result"]
        self.assertTrue(value["private_source_restored"])
        self.assertIn("synthetic launch refusal", value["error"])
        self.assertEqual(value["commands"][-1]["status"], "interrupted")
        self.assertIn("stdout", value["commands"][-1])
        self.assertIn("stderr", value["commands"][-1])
        self.assertTrue(Path(value["seals"]["completion"]["archive"]["path"]).is_file())

    def test_missing_positive_case_is_rejected_before_clone(self):
        self.retained["result"]["compiled_test_ids"] = []
        stage = self.execute()
        self.assertEqual(stage["status"], "failed")
        self.assertEqual(stage["result"]["commands"], [])
        self.assertFalse(Path(stage["result"]["private_source"]).exists())

    def test_ambiguous_or_absent_guard_is_not_mutated(self):
        for raw in (b"no guard", G.BEFORE * 2):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                G.mutate(raw)
        self.assertEqual(G.mutate(self.original).replace(G.AFTER, G.BEFORE, 1), self.original)

    def test_replay_rejects_changed_report_or_missing_required_archive_member(self):
        stage = self.execute()
        self.assertEqual(stage["status"], "passed")
        archive = T.freeze(self.run)
        for label in ("pretest", "completion"):
            changed = deepcopy(stage)
            changed["result"]["seals"][label]["entries"].pop(next(iter(changed["result"]["seals"][label]["entries"])))
            with self.subTest(label=label), self.assertRaises(ValueError):
                G.replay(self.repo, self.output, self.run.summary, archive["entries"], changed)
        changed = deepcopy(stage)
        changed["result"]["commands"][-1]["command"].append("--retries=1")
        with self.assertRaises(ValueError):
            G.replay(self.repo, self.output, self.run.summary, archive["entries"], changed)
        junit = Path(stage["result"]["junit"]["path"])
        junit.write_bytes(junit.read_bytes().replace(b"status: ready", b"status: changed"))
        with self.assertRaises(ValueError):
            G.replay(self.repo, self.output, self.run.summary, archive["entries"], stage)

    def test_replay_rejects_private_checkout_command_or_working_directory_drift(self):
        stage = self.execute()
        self.assertEqual(stage["status"], "passed")
        archive = T.freeze(self.run)
        for index, field in ((0, "command"), (0, "cwd"), (1, "command"), (1, "cwd"),
                             (2, "cwd"), (3, "cwd"), (4, "cwd")):
            changed = deepcopy(stage)
            command = changed["result"]["commands"][index]
            if field == "command":
                command[field][-1] = "different-checkout"
            else:
                command[field] += "-different"
            with self.subTest(index=index, field=field), self.assertRaisesRegex(
                    ValueError, "clone, checkout or private working directory differs"):
                G.replay(self.repo, self.output, self.run.summary, archive["entries"], changed)
        for field in ("private_source", "private_target"):
            changed = deepcopy(stage)
            changed["result"][field] += "-different"
            with self.subTest(field=field), self.assertRaisesRegex(
                    ValueError, "clone, checkout or private working directory differs"):
                G.replay(self.repo, self.output, self.run.summary, archive["entries"], changed)

    def assert_alternate_inventory_target_rejected(self, change_target):
        stage = self.execute()
        self.assertEqual(stage["status"], "passed")
        value = stage["result"]
        command_inputs = [(row["command"], row["cwd"]) for row in value["commands"]]
        recorded_target = value["private_target"]
        original = deepcopy(value["custody"]["inventory"])
        inventory = Path(original["path"])
        data = json.loads(inventory.read_bytes())
        alternate = self.root / "self-consistent-alternate-target"
        alternate.mkdir()
        data["rust-build-meta"]["build-directory"] = str(alternate)
        if change_target:
            data["rust-build-meta"]["target-directory"] = str(alternate)
            for row in value["custody"]["preserved"]["executables"]:
                source = Path(row["original"]["path"])
                copied = alternate / source.name
                copied.write_bytes(source.read_bytes())
                copied.chmod(row["original"]["mode"])
                row["original"] = C.identity(copied)
                data["rust-suites"][row["binary_id"]]["binary-path"] = str(copied)
        inventory.write_text(json.dumps(data))
        changed = C.identity(inventory)
        def replace_record(node):
            if isinstance(node, dict):
                if node == original:
                    node.clear()
                    node.update(changed)
                else:
                    for child in node.values():
                        replace_record(child)
            elif isinstance(node, list):
                for child in node:
                    replace_record(child)
        replace_record(self.run.summary)
        for label, row in list(value["seals"].items()):
            path = Path(row["archive"]["path"])
            path.unlink()
            value["seals"][label] = G.seal(path, [Path(item["path"]) for item in row["entries"].values()])
        report = Path(value.pop("report")["path"])
        report.unlink()
        value["report"] = C.put(report, (json.dumps(value, indent=2) + "\n").encode())
        self.assertEqual(command_inputs, [(row["command"], row["cwd"]) for row in value["commands"]])
        self.assertEqual(value["private_target"], recorded_target)
        archived = T.freeze(self.run)
        admitted, _ = T.replay_bundle(self.output, self.run.summary, archived["entries"],
                                      {"result": value["custody"]})
        self.assertEqual(admitted, data)
        with self.assertRaisesRegex(ValueError, "inventory target/build directory differs from its private target"):
            G.replay(self.repo, self.output, self.run.summary, archived["entries"], stage)

    def test_replay_rejects_self_consistent_alternate_inventory_target(self):
        self.assert_alternate_inventory_target_rejected(True)

    def test_replay_rejects_only_altered_inventory_build_directory(self):
        self.assert_alternate_inventory_target_rejected(False)

    def test_junit_rejects_wrong_case_timeout_retries_and_aggregate_drift(self):
        root = ET.Element("testsuites")
        suite = ET.SubElement(root, "testsuite", tests="1", failures="1", errors="0", skipped="0")
        case = ET.SubElement(suite, "testcase", classname=G.PACKAGE, name=G.CASE)
        failure = ET.SubElement(case, "failure", type="test failure")
        failure.text = "evicted long-poll read should fail: ReadResponse { ready }"
        path = self.root / "failure.xml"
        changes = [
            lambda r: r.find(".//testcase").set("name", "different_case"),
            lambda r: r.find(".//failure").set("type", "test timeout"),
            lambda r: setattr(r.find(".//failure"), "text", "an evicted read must finish: timed out"),
            lambda r: ET.SubElement(r.find(".//testcase"), "flakyFailure"),
            lambda r: ET.SubElement(r.find(".//testcase"), "error"),
            lambda r: ET.SubElement(r.find(".//testcase"), "skipped"),
            lambda r: r.find("testsuite").set("failures", "0"),
            lambda r: r.find("testsuite").append(deepcopy(r.find(".//testcase"))),
        ]
        path.write_bytes(ET.tostring(root))
        self.assertTrue(G.admit_failure(path, 100, [G.PACKAGE, G.CASE])["specified_assertion"])
        for index, change in enumerate(changes):
            value = deepcopy(root)
            change(value)
            path.write_bytes(ET.tostring(value))
            with self.subTest(index=index), self.assertRaises(ValueError):
                G.admit_failure(path, 100, [G.PACKAGE, G.CASE])

    def test_lost_retained_binary_after_preseal_cannot_start_the_test(self):
        original_seal = G.seal
        def sealing(path, paths):
            result = original_seal(path, paths)
            if path.name == "pretest.tar.gz":
                selected = next(p for p in paths if p.name.endswith("control-elf"))
                selected.unlink()
            return result
        with patch.object(G, "seal", side_effect=sealing):
            stage = self.execute()
        self.assertEqual(stage["status"], "failed")
        value = stage["result"]
        self.assertNotIn("test", [row["name"] for row in value["commands"]])
        self.assertTrue(value["private_source_restored"])
        self.assertTrue(Path(value["seals"]["pretest"]["archive"]["path"]).is_file())
        self.assertTrue(Path(value["seals"]["completion"]["archive"]["path"]).is_file())

    def test_archive_rejects_symlink_even_with_matching_bytes_and_mode(self):
        source = self.root / "regular"
        source.write_bytes(b"same bytes")
        saved = G.seal(self.root / "good.tar.gz", [source])
        name, record = next(iter(saved["entries"].items()))
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as archive:
            member = tarfile.TarInfo(name)
            member.type, member.linkname, member.mode = tarfile.SYMTYPE, str(source), record["mode"]
            archive.addfile(member)
        stream.seek(0)
        with self.assertRaises(ValueError):
            G.verify_seal(stream, saved["entries"])


if __name__ == "__main__":
    unittest.main()
