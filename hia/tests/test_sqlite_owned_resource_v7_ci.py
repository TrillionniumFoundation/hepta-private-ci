"""Controller controls; synthetic artifacts here are never product qualification."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tarfile
import tempfile
import types
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlite_owned_resource_v7_ci as CI
import qualification_custody as C
import validate as V
import validation_matrix as M

ROOT = Path(__file__).resolve().parents[2]


class Response(io.BytesIO):
    def __init__(self, data, url, status=200):
        super().__init__(data)
        self.url, self.status, self.headers = url, status, {}

    def geturl(self):
        return self.url


class SourceControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo = self.root / "repo"
        (self.repo / "hia").mkdir(parents=True)
        (self.repo / "codex-rs/utils/hia-native").mkdir(parents=True)
        self.payload = b"controller-only locked official-source fixture\n"
        contract = json.loads((ROOT / "hia/sqlite_owned_resource_v7.package_contract.json").read_bytes())
        contract["sqlite"]["checksum"] = hashlib.sha256(self.payload).hexdigest()
        self.contract = self.repo / "hia/sqlite_owned_resource_v7.package_contract.json"
        self.contract.write_text(json.dumps(contract))
        sqlite = contract["sqlite"]
        self.lock = self.repo / "codex-rs/Cargo.lock"
        self.lock.write_text('version = 4\n\n[[package]]\n' + "".join(
            key + " = " + json.dumps(sqlite[key]) + "\n" for key in ("name", "version", "source", "checksum")))
        self.url = "https://static.crates.io/crates/libsqlite3-sys/libsqlite3-sys-0.39.1.crate"

    def test_explicit_feature_keeps_optional_dependency_and_no_default_activation(self):
        cargo = self.repo / "codex-rs/utils/hia-native/Cargo.toml"
        cargo.write_text("[features]\n[dependencies]\n")
        self.assertFalse(CI.required(self.repo))
        valid = ('[features]\nsqlite-owned-resource-v7=["hia-native","dep:libc"]\n'
                 '[dependencies.libc]\noptional=true\n')
        cargo.write_text(valid)
        self.assertTrue(CI.required(self.repo))
        for text in (valid.replace("optional=true", "optional=false"), valid.replace('"dep:libc"', '"libc"')):
            cargo.write_text(text)
            with self.assertRaises(ValueError):
                CI.required(self.repo)

    def test_official_locked_download_does_not_consult_cargo_cache(self):
        def opened(request, **options):
            self.assertEqual(request.full_url, self.url)
            self.assertTrue(options["context"].check_hostname)
            self.assertEqual(options["timeout"], 30)
            return Response(self.payload, self.url)

        with mock.patch.object(CI.urllib.request, "urlopen", side_effect=opened), \
                mock.patch.dict(os.environ, {"CARGO_HOME": "/nonexistent/controller-cargo-cache"}):
            result = CI.download(self.repo, self.root / "download")
        self.assertFalse(result["cargo_cache_used"])
        self.assertEqual(Path(result["archive"]["path"]).read_bytes(), self.payload)
        self.assertEqual(result["url"], self.url)
        self.assertFalse(list((self.root / "download").glob("*.partial")))

    def test_lock_mismatch_is_rejected_before_network_or_output_creation(self):
        self.lock.write_text(self.lock.read_text().replace(hashlib.sha256(self.payload).hexdigest(), "f" * 64))
        with mock.patch.object(CI.urllib.request, "urlopen") as opened:
            with self.assertRaises(ValueError):
                CI.download(self.repo, self.root / "download")
        opened.assert_not_called()
        self.assertFalse((self.root / "download").exists())

    def test_http_redirect_status_encoding_and_wrong_bytes_are_rejected(self):
        for index, (data, url, status, encoding) in enumerate((
                (self.payload, self.url + "?redirect", 200, "identity"),
                (self.payload, self.url, 206, "identity"),
                (self.payload, self.url, 200, "gzip"),
                (b"other source", self.url, 200, "identity"))):
            with self.subTest(index=index):
                response = Response(data, url, status)
                response.headers["Content-Encoding"] = encoding
                with mock.patch.object(CI.urllib.request, "urlopen", return_value=response):
                    with self.assertRaises(ValueError):
                        CI.download(self.repo, self.root / str(index))

    def test_source_input_change_during_download_is_rejected(self):
        response = Response(self.payload, self.url)
        original = response.read

        def read(size):
            data = original(size)
            if data:
                self.lock.write_text(self.lock.read_text() + "\n# changed\n")
            return data

        response.read = read
        with mock.patch.object(CI.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "changed during"):
                CI.download(self.repo, self.root / "download")

    def test_transfer_byte_and_wall_bounds_are_enforced(self):
        with mock.patch.object(CI.urllib.request, "urlopen", return_value=Response(self.payload, self.url)), \
                mock.patch.object(CI, "MAX_CRATE_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "bound"):
                CI.download(self.repo, self.root / "bytes")
        with mock.patch.object(CI.urllib.request, "urlopen", return_value=Response(self.payload, self.url)), \
                mock.patch.object(CI.time, "monotonic", side_effect=[0, 61]):
            with self.assertRaisesRegex(ValueError, "bound"):
                CI.download(self.repo, self.root / "time")

    def test_existing_and_symlink_output_are_not_reused(self):
        existing = self.root / "existing"
        existing.mkdir()
        link = self.root / "link"
        link.symlink_to(existing, target_is_directory=True)
        for output in (existing, link):
            with mock.patch.object(CI.urllib.request, "urlopen") as opened:
                with self.assertRaises(ValueError):
                    CI.download(self.repo, output)
                opened.assert_not_called()

    def test_producer_uses_actual_capture_and_current_lock_explicitly(self):
        output, hepta, python = self.root / "out", self.root / "hepta", Path(sys.executable).resolve()
        argv = CI.command(self.repo, output, hepta, python)
        self.assertEqual(argv[:2], [str(python), str(self.repo / "hia/sqlite_owned_resource_v7_producer.py")])
        pairs = dict(zip(argv[2::2], argv[3::2], strict=True))
        self.assertEqual(set(pairs), {"--source-root", "--source-manifest", "--hepta-root", "--preparation",
                                     "--preparation-report", "--sqlite-crate", "--cargo-lock", "--output"})
        self.assertEqual(pairs["--preparation"], str(output / "reports/native-source-preparation"))
        self.assertEqual(pairs["--preparation-report"], str(output / "reports/native-source-preparation.json"))
        self.assertEqual(pairs["--cargo-lock"], str(self.lock))
        self.assertEqual(pairs["--output"], str(output / CI.ROOT / "package"))

    def test_missing_original_capture_blocks_package_without_hiding_other_stages(self):
        output = self.root / "validation"
        output.mkdir()
        run = V.Run(output)
        with mock.patch.object(CI, "download") as download, \
                mock.patch.object(V.subprocess, "run") as execute, contextlib.redirect_stdout(io.StringIO()):
            last, environment = CI.prepare(run, self.repo, self.root / "hepta", {}, (), None, sys.executable)
            unrelated = run.stage("independent-observation", check=lambda _: {"checked": True})
        self.assertEqual(last["status"], "blocked")
        self.assertEqual(environment, {})
        self.assertEqual([row["status"] for row in run.summary["stages"][:4]],
                         ["failed", "blocked", "blocked", "blocked"])
        self.assertEqual(unrelated["status"], "passed")
        download.assert_not_called()
        execute.assert_not_called()


class ArchiveAndPlanControls(unittest.TestCase):
    def test_archive_roundtrip_preserves_every_byte_and_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            inputs = root / "inputs"
            inputs.mkdir()
            (inputs / "data").write_bytes(b"data")
            (inputs / "runner").write_bytes(b"executable-control")
            (inputs / "runner").chmod(0o751)
            record = CI.seal(inputs, root / "evidence.tar.gz")
            moved = root / "moved"
            moved.mkdir()
            CI.verify_archive(root / "evidence.tar.gz", record["members"], moved)
            self.assertEqual((moved / "runner").read_bytes(), b"executable-control")
            self.assertEqual(stat.S_IMODE((moved / "runner").stat().st_mode), 0o751)
            wrong = copy.deepcopy(record["members"])
            wrong["runner"]["mode"] = 0o600
            with self.assertRaises(ValueError):
                CI.verify_archive(root / "evidence.tar.gz", wrong)
            wrong = copy.deepcopy(record["members"])
            wrong["data"]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                CI.verify_archive(root / "evidence.tar.gz", wrong)

    def test_archive_missing_extra_duplicate_and_symlink_entries_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            raw = b"retained"
            expected = {"item": {"path": str(root / "item"), "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest(), "mode": 0o600}}
            for index, entries in enumerate(([], [("extra", False)], [("item", False), ("item", False)],
                                            [("item", True)])):
                path = root / str(index)
                with tarfile.open(path, "w:gz") as archive:
                    for name, symlink in entries:
                        info = tarfile.TarInfo(name)
                        info.mode = 0o600
                        if symlink:
                            info.type, info.linkname = tarfile.SYMTYPE, "/outside"
                            archive.addfile(info)
                        else:
                            info.size = len(raw)
                            archive.addfile(info, io.BytesIO(raw))
                with self.subTest(index=index), self.assertRaises(ValueError):
                    CI.verify_archive(path, expected)

    def test_plan_adds_provider_and_native_full_runtime_without_removing_old_gates(self):
        data = {"domain_abi_modules": [], "platform_components": [], "owners": [],
                "lock": {"modules": []}}
        for mode in ("default", "native", "all"):
            old = M.plan(data, mode, True)
            current = M.plan({**data, "sqlite_owned_resource_v7": True}, mode, True)
            extra = set(CI.STAGES)
            if mode != "default":
                extra.update(CI.RUNTIME + suffix for suffix in ("-fixture-environment", "-compiled-custody", "-pretest", "", "-posthash"))
                self.assertEqual(current["junit"][CI.RUNTIME],
                                 {"package": CI.PACKAGE, "mode": "native",
                                  "features": [CI.FEATURE], "v7_resource": True})
            self.assertEqual(set(current["stages"]) - set(old["stages"]), extra)
            self.assertTrue(set(old["stages"]) <= set(current["stages"]))
            self.assertTrue(set(old["junit"]) <= set(current["junit"]))
            for name, counter in old["reports"].items():
                self.assertEqual(current["reports"][name], counter)
        with self.assertRaises(ValueError):
            M.plan({**data, "sqlite_owned_resource_v7": "enabled"}, "native", True)

    def test_matrix_must_replay_declared_provider(self):
        summary = {"stages": [], "plan": {"complete_consumer_gate_enabled": False, "consumer_modes": [],
                   "owner_packages": [], "junit": {}, "reports": {}, "sqlite_owned_resource_v7": True}}
        with mock.patch.object(CI, "replay", side_effect=ValueError("actual-provider-rejection")) as replay:
            with self.assertRaisesRegex(ValueError, "actual-provider-rejection"):
                M.check_evidence(Path("/repo"), Path("/out"), summary)
        replay.assert_called_once()

    def test_runtime_replay_cannot_accept_zero_or_missing_owner_execution(self):
        with self.assertRaisesRegex(ValueError, "did not complete"):
            CI.replay_runtime(Path("/repo"), Path("/out"), {"stages": []}, V.owner_command)


class RuntimeControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo, self.output, self.target = (self.root / name for name in ("repo", "out", "native-target"))
        (self.repo / "codex-rs").mkdir(parents=True)
        self.output.mkdir()
        self.target.mkdir()
        self.run = V.Run(self.output)
        self.run.summary.update(output_root=str(self.output), source_root=str(self.repo))
        self.run.summary["cargo_targets"]["native"] = str(self.target)
        self.config = self.output / "nextest.toml"
        self.store = self.output / "nextest"
        self.config.write_text("[store]\ndir=" + json.dumps(str(self.store)) +
                               '\n[profile.local.junit]\npath="junit.xml"\n')
        self.run.summary["external_configuration_hashes"][str(self.config)] = C.sha(self.config)
        self.provider = self.output / "reports" / (CI.STAGES[3] + ".json")
        self.provider.write_text('{"controller_fixture_only": true}\n')
        self.run.summary["sqlite_owned_resource_v7"] = {"report": C.identity(self.provider)}
        self.executable = self.target / "v7-tests"
        self.helper = self.target / "fixture-helper"
        for path in (self.executable, self.helper):
            path.write_bytes(b"\x7fELFsynthetic-controller-only")
            path.chmod(0o751)
        self.binary = CI.PACKAGE
        self.ids = [[self.binary, name] for name in ("actual_case", "ignored_original_case")]
        self.inventory = {
            "test-count": len(self.ids),
            "rust-build-meta": {"target-directory": str(self.target), "non-test-binaries":
                {"controller-package": [{"name": "fixture-helper", "kind": "bin", "path": "fixture-helper"}]}},
            "rust-suites": {self.binary: {"binary-id": self.binary, "package-name": CI.PACKAGE,
                "binary-path": str(self.executable), "status": "listed", "testcases":
                {name: {"kind": "test", "filter-match": {"status": "matches"}, "ignored": index == 1}
                 for index, (_, name) in enumerate(self.ids)}}},
        }
        self.environment = {
            CI.ENVIRONMENT: str(self.output / CI.ROOT / "package"),
            CI.FIXTURE_ENVIRONMENT: str(self.output / CI.ROOT / "fixtures/databases"),
            "CODEX_HIA_NATIVE_LIB_DIR": str(self.output / "native")}
        self.seeds = self.output / CI.ROOT / "fixtures/databases"
        self.seeds.mkdir(parents=True)
        for name in ("success_delivery", "detached_storage_classes"):
            (self.seeds / (name + ".sqlite")).write_bytes(b"controller-only original fixture " + name.encode())
        self.outside = self.root / "outside"
        self.outside.mkdir()
        (self.outside / "not-an-artifact").write_bytes(b"outside-target-must-not-be-read")
        self.commands = []
        self.behavior = "success"
        self.dependencies = ()

    def execute_fixture(self, command, **kwargs):
        self.commands.append(command)
        if command[0] == "cargo":
            self.assertEqual(command, [*V.qualification.full_inventory_command(CI.PACKAGE, False, self.config),
                                       "--features", CI.FEATURE])
            kwargs["stdout"].write(json.dumps(self.inventory).encode())
        else:
            self.assertEqual(command, [*V.owner_command(CI.PACKAGE, False, self.config),
                                       "--features", CI.FEATURE])
            self.assertEqual(command[command.index("--run-ignored") + 1], "all")
            self.assertEqual(command[command.index("--no-tests") + 1], "fail")
            self.assertEqual(command[command.index("--retries") + 1], "0")
            self.assertNotIn("-E", command)
            working = Path(kwargs["env"][CI.FIXTURE_ENVIRONMENT])
            self.assertEqual(working, self.output / (CI.RUNTIME + "-fixtures"))
            self.assertNotEqual(working, self.seeds)
            (working / "produced").mkdir()
            (working / "produced/case.sqlite").write_bytes(b"controller-only new database observation")
            (working / "case-link").symlink_to(self.outside / "not-an-artifact")
            (working / "directory-link").symlink_to(self.outside, target_is_directory=True)
            if self.behavior == "changed-seed":
                (working / "success_delivery.sqlite").write_bytes(b"changed original seed")
            if self.behavior == "changed-provider-seed":
                (self.seeds / "success_delivery.sqlite").write_bytes(b"changed sealed provider seed")
            ids = self.ids[:1] if self.behavior == "missing-case" else self.ids
            document = ET.Element("testsuites")
            suite = ET.SubElement(document, "testsuite", tests=str(len(ids)), failures="0", errors="0", skipped="0")
            for binary, name in ids:
                ET.SubElement(suite, "testcase", classname=binary, name=name)
            path = self.store / "local/junit.xml"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(ET.tostring(document))
            kwargs["stderr"].write((str(len(ids)) + " passed, 0 skipped\n").encode())
            if self.behavior == "changed-elf":
                self.executable.write_bytes(self.executable.read_bytes() + b"changed")
            if self.behavior == "changed-archive":
                path = self.output / CI.RUNTIME_ARCHIVE
                path.write_bytes(path.read_bytes() + b"changed")
            if self.behavior == "command-failure":
                return types.SimpleNamespace(returncode=100)
        return types.SimpleNamespace(returncode=0)

    def execute(self):
        with mock.patch.object(V.subprocess, "run", side_effect=self.execute_fixture), \
                mock.patch.object(CI, "recheck", return_value={"source_provider_unchanged": True,
                                                            "old_v6_identity_supplied": False}), \
                contextlib.redirect_stdout(io.StringIO()):
            result = CI.owner_tests(self.run, self.repo, self.config, self.environment, self.dependencies,
                                    V.owner_command, V.junit_result)
        return result, {row["name"]: row for row in self.run.summary["stages"]}

    def test_full_inventory_original_command_and_pretest_seal_replay(self):
        old = self.store / "local/junit.xml"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"previous-JUnit-observation")
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        self.assertTrue(all(row["status"] == "passed" for row in stages.values()))
        self.assertEqual(result["result"]["exact_execution"]["executed_test_ids"], self.ids)
        before = stages[CI.RUNTIME + "-pretest"]["result"]
        self.assertEqual(len(before["retained"]["members"]), 8)
        self.assertEqual(Path(before["inputs"]["previous-junit.xml"]["retained"]["path"]).read_bytes(),
                         b"previous-JUnit-observation")
        replayed = CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)
        self.assertEqual(replayed["executed_test_count"], 2)
        self.assertFalse(replayed["whole_product_writer_qualified"])
        files = stages[CI.RUNTIME + "-posthash"]["result"]["runtime_files"]
        self.assertEqual(files["members"]["case-link"]["kind"], "symlink")
        self.assertEqual(files["members"]["directory-link"]["kind"], "symlink")
        self.assertFalse(any(name.startswith("directory-link/") for name in files["members"]))
        self.assertEqual(files["members"]["produced"]["kind"], "directory")
        self.assertFalse(files["links_followed"])
        with tarfile.open(files["archive"]["path"], "r:gz") as archive:
            for member in archive:
                if member.isfile():
                    self.assertNotIn(b"outside-target-must-not-be-read", archive.extractfile(member).read())

    def test_failed_provider_blocks_only_dependent_runtime_stages(self):
        self.dependencies = ({"name": "failed-provider", "status": "failed"},)
        self.environment = {}
        result, stages = self.execute()
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(all(row["status"] == "blocked" for row in stages.values()))
        self.assertFalse(self.commands)
        with contextlib.redirect_stdout(io.StringIO()):
            other = self.run.stage("other-original-obligation", check=lambda _: {"observed": True})
        self.assertEqual(other["status"], "passed")

    def test_changed_working_seed_is_preserved_but_rejected(self):
        self.behavior = "changed-seed"
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        post = stages[CI.RUNTIME + "-posthash"]
        self.assertEqual(post["status"], "failed")
        self.assertIn("source fixture changed", post["error"])
        self.assertTrue(Path(post["runtime_files"]["archive"]["path"]).is_file())

    def test_changed_sealed_provider_seed_is_rejected(self):
        self.behavior = "changed-provider-seed"
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_missing_original_junit_case_cannot_pass_complete_runtime(self):

        self.behavior = "missing-case"
        result, stages = self.execute()
        self.assertEqual(result["status"], "failed")
        self.assertIn("exact compiled", result["error"])
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "passed")
        with self.assertRaises(ValueError):
            CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)

    def test_tested_elf_change_is_rejected_after_execution(self):
        self.behavior = "changed-elf"
        result, stages = self.execute()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")

    def test_pretest_seal_failure_blocks_test_launch(self):
        with mock.patch.object(CI, "seal", side_effect=OSError("synthetic archive storage failure")):
            result, stages = self.execute()
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(stages[CI.RUNTIME + "-pretest"]["status"], "failed")
        self.assertEqual([command[0] for command in self.commands], ["cargo"])

    def test_lost_pretest_archive_is_not_hidden_by_behavior_success(self):
        self.behavior = "changed-archive"
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(stages[CI.RUNTIME + "-posthash"]["status"], "failed")
        with self.assertRaises(ValueError):
            CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)

    def test_failed_command_still_retains_new_junit_without_counting_pass(self):
        self.behavior = "command-failure"
        result, stages = self.execute()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["returncode"], 100)
        with self.assertRaises(ValueError):
            CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)
        post = stages[CI.RUNTIME + "-posthash"]
        self.assertEqual(post["status"], "passed")
        self.assertEqual(C.identity(post["execution_junit"]["path"]), post["execution_junit"])

    def test_replay_rejects_filtered_command_and_missing_helper_member(self):
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        original = copy.deepcopy(self.run.summary)
        stages[CI.RUNTIME]["command"].extend(["-E", "test(only_one)"])
        with self.assertRaises(ValueError):
            CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)
        self.run.summary = original
        pretest = next(row for row in original["stages"] if row["name"] == CI.RUNTIME + "-pretest")
        del pretest["result"]["retained"]["members"]["non-test/0-fixture-helper"]
        with self.assertRaises(ValueError):
            CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)


    def test_original_transport_retains_previous_junit_after_shared_store_overwrite(self):
        import qualification_transport as transport
        old = self.store / "local/junit.xml"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"previous-JUnit-observation")
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        for name in ("source.tar", "source-inventory.json"):
            path = self.output / name
            path.write_bytes(b"controller-only transport census input")
            self.run.summary[name] = C.identity(path)
        value = transport.freeze(self.run)
        previous = stages[CI.RUNTIME + "-pretest"]["result"]["inputs"]["previous-junit.xml"]
        location = Path(previous["source_observation"]["location"])
        self.assertEqual(location, old)
        self.assertNotIn(location.relative_to(self.output).as_posix(), value["entries"])
        saved = Path(previous["retained"]["path"])
        self.assertEqual(value["entries"][saved.relative_to(self.output).as_posix()], previous["retained"])
        self.assertEqual(saved.read_bytes(), b"previous-JUnit-observation")
        replayed = CI.replay_runtime(self.repo, self.output, self.run.summary, V.owner_command)
        self.assertEqual(replayed["executed_test_count"], 2)

    def test_original_transport_still_rejects_changed_previous_junit_copy(self):
        import qualification_transport as transport
        old = self.store / "local/junit.xml"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"previous-JUnit-observation")
        result, stages = self.execute()
        self.assertEqual(result["status"], "passed")
        for name in ("source.tar", "source-inventory.json"):
            path = self.output / name
            path.write_bytes(b"controller-only transport census input")
            self.run.summary[name] = C.identity(path)
        previous = stages[CI.RUNTIME + "-pretest"]["result"]["inputs"]["previous-junit.xml"]
        Path(previous["retained"]["path"]).write_bytes(b"changed previous JUnit copy")
        with self.assertRaisesRegex(ValueError, "evidence changed before transport"):
            transport.freeze(self.run)


if __name__ == "__main__":
    unittest.main()
