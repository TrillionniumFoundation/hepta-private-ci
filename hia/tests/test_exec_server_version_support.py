"""Synthetic orchestration controls; these never claim Rust or release execution."""

from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exec_server_version_support as support
import validate
from test_exec_server_resume_guard import ResumeGuardControls


class SupportControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="exec-skew-control-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "source"
        self.target = self.root / "target"
        self.target.mkdir()
        self.fixture = self.root / "fixtures/default/current/codex"
        self.fixture.parent.parent.mkdir(parents=True)
        for package, directory in support.PACKAGES.items():
            path = self.repo / "codex-rs" / directory
            (path / "src").mkdir(parents=True)
            (path / "Cargo.toml").write_text('[package]\nname = ' + json.dumps(package) + '\n')
            (path / "src/lib.rs").write_text("// synthetic source identity\n")
            (path / "src/main.rs").write_text("// synthetic source identity\n")
        self.binary = self.target / "codex"
        self.binary.write_bytes(b"synthetic current binary\n")
        self.binary.chmod(0o755)
        self.harness = self.target / "relay"
        self.harness.write_bytes(b"synthetic test harness\n")
        self.harness.chmod(0o755)
        self.log = self.root / "cargo.jsonl"

    def unit(self, package, name, kind, features, executable=None):
        root = self.repo / "codex-rs" / support.PACKAGES[package]
        return {"reason": "compiler-artifact", "package_id": root.as_uri().replace("file:", "path+file:")
                + "#" + package + "@0.0.0", "manifest_path": str(root / "Cargo.toml"),
                "target": {"name": name, "kind": [kind], "crate_types": [kind],
                           "src_path": str(root / "src" / ("main.rs" if kind == "bin" else "lib.rs"))},
                "features": features, "profile": {"test": False}, "fresh": False,
                "executable": str(executable) if executable else None,
                "filenames": [str(executable)] if executable else []}

    def cargo(self, native, success=True):
        rows = [self.unit("codex-cli", "codex", "bin", ["hia-native"] if native else [], self.binary),
                self.unit(support.PACKAGE, "codex_exec_server", "lib",
                          sorted(support.EXEC_NATIVE) if native else [])]
        if native:
            rows.append(self.unit("codex-utils-hia-native", "codex_utils_hia_native", "lib",
                                  ["fd-transfer", "exec-noise-framing"]))
        return [*rows, {"reason": "build-finished", "success": success}]

    def capture(self, rows, native=False, tail=""):
        self.log.write_text("".join(json.dumps(row) + "\n" for row in rows) + tail)
        item = {}
        return support.capture_current(self.repo, self.log, self.target, native, self.fixture, item)

    def test_native_command_and_actual_exec_dependency_are_both_required(self):
        self.assertEqual(support.cli_command(True)[-2:],
                         ["--features", "codex-cli/hia-native,codex-exec-server/hia-native"])
        self.assertNotIn("--features", support.cli_command(False))
        value = self.capture(self.cargo(True), True)
        self.assertEqual(set(value["dependencies"][support.PACKAGE]["features"]), support.EXEC_NATIVE)
        self.assertNotEqual(self.fixture.stat().st_ino, self.binary.stat().st_ino)
        self.assertEqual(self.fixture.stat().st_nlink, 1)

    def test_default_cli_cannot_be_counted_as_a_native_exec_consumer(self):
        rows = self.cargo(True)
        rows[1]["features"] = []
        with self.assertRaisesRegex(ValueError, "actual Exec-server mode"):
            self.capture(rows, True)
        self.assertTrue(self.fixture.is_file())
        self.assertTrue((self.fixture.parent.parent / "current-cargo-preservation.json").is_file())

    def test_partial_failed_build_preserves_emitted_cli_and_stays_failed(self):
        with self.assertRaisesRegex(ValueError, "did not finish successfully"):
            self.capture(self.cargo(False, False))
        receipt = json.loads((self.fixture.parent.parent / "current-cargo-preservation.json").read_text())
        self.assertEqual(len(receipt["binaries"]), 1)
        self.assertEqual(receipt["binaries"][0]["frozen"]["sha256"], support.record(self.binary)["sha256"])

    def test_truncated_cargo_json_cannot_be_admitted_as_success(self):
        with self.assertRaisesRegex(ValueError, "did not finish successfully"):
            self.capture(self.cargo(False)[:-1], tail='{"reason":')
        self.assertTrue(self.fixture.exists())

    def test_other_checkout_cli_is_rejected(self):
        rows = self.cargo(False)
        rows[0]["package_id"] = "path+file:///elsewhere#codex-cli@0.0.0"
        with self.assertRaisesRegex(ValueError, "not from this checkout"):
            self.capture(rows)
        self.assertFalse(self.fixture.exists())

    def inventory_data(self):
        case = {"kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
        relay = {name: deepcopy(case) for name in (*support.TESTS, "ordinary_relay_test")}
        other = {"ordinary_unit_test": deepcopy(case)}
        data = {"rust-build-meta": {"target-directory": str(self.target)}, "test-count": 4,
                "rust-suites": {}}
        for name, cases in ((support.BINARY, relay), (support.PACKAGE, other),
                            (support.PACKAGE + "::empty", {})):
            data["rust-suites"][name] = {"binary-id": name, "package-name": support.PACKAGE,
                "binary-path": str(self.harness), "binary-name": name.split("::")[-1],
                "status": "listed", "testcases": cases}
        return data

    def write_inventory(self, data, name):
        path = self.root / name
        path.write_text(json.dumps(data))
        return path

    def selections(self):
        data = self.inventory_data()
        full = support.inventory(self.write_inventory(data, "full.json"))
        filtered = deepcopy(data)
        filtered["rust-suites"][support.PACKAGE].update(status="skipped", testcases={})
        filtered["rust-suites"][support.PACKAGE + "::empty"].update(status="skipped", testcases={})
        filtered["test-count"] = 3
        filtered["rust-suites"][support.BINARY]["testcases"]["ordinary_relay_test"]["filter-match"] = {
            "status": "mismatch", "reason": "expression"}
        pair = support.inventory(self.write_inventory(filtered, "pair.json"), full)
        return full, pair, filtered

    def test_actual_filtered_inventory_retains_skipped_binary_identities(self):
        full, pair, _ = self.selections()
        self.assertEqual(len(full["selected"]), 4)
        self.assertEqual(pair["selected"], sorted([[support.BINARY, name] for name in support.TESTS]))
        self.assertEqual(len(pair["excluded"]), 2)
        self.assertEqual(pair["data"]["test-count"], 3)
        self.assertEqual(pair["reported_test_skip_count"], 1)
        self.assertEqual(pair["skipped_binary_ids"], [support.PACKAGE, support.PACKAGE + "::empty"])
        self.assertEqual(full["empty_binary_ids"], [support.PACKAGE + "::empty"])
        self.assertEqual(full["skipped_binary_ids"], [])

    def test_listed_empty_binary_is_preserved_without_becoming_a_binary_skip(self):
        full, _, data = self.selections()
        data["rust-suites"][support.PACKAGE + "::empty"]["status"] = "listed"
        pair = support.inventory(self.write_inventory(data, "listed-empty.json"), full)
        self.assertEqual(pair["skipped_binary_ids"], [support.PACKAGE])
        self.assertIn(support.PACKAGE + "::empty", pair["listed_binary_ids"])
        self.assertEqual(pair["reported_test_skip_count"], 1)

    def test_unknown_binary_or_changed_descriptor_cannot_be_hidden_as_skipped(self):
        full, _, data = self.selections()
        data["rust-suites"][support.PACKAGE]["binary-path"] = "/different/binary"
        with self.assertRaisesRegex(ValueError, "descriptor changed"):
            support.inventory(self.write_inventory(data, "bad.json"), full)

    def test_omitted_skew_id_is_not_a_passing_empty_selection(self):
        data = self.inventory_data()
        del data["rust-suites"][support.BINARY]["testcases"][support.TESTS[0]]
        data["test-count"] -= 1
        with self.assertRaisesRegex(ValueError, "both actual version-skew"):
            support.inventory(self.write_inventory(data, "missing.json"))

    def test_exact_junit_rejects_missing_failed_duplicate_and_flaky_results(self):
        _, pair, _ = self.selections()
        log = self.root / "nextest.stderr"
        log.write_text("Starting 2 tests across 1 binary (1 test and \x1b[38:2:255:128:0m2\x1b[0m binaries skipped)\n"
                       "Summary: 2 tests passed, \x1b[33m1\x1b[0m skipped\n")
        path = self.root / "junit.xml"
        def xml(keys):
            root = ET.Element("testsuites")
            suite = ET.SubElement(root, "testsuite", tests=str(len(keys)), failures="0", errors="0")
            for binary, name in keys:
                ET.SubElement(suite, "testcase", classname=binary, name=name)
            return root
        root = xml(pair["selected"])
        ET.ElementTree(root).write(path)
        self.assertEqual(support.admit_junit(path, log, pair)["tests"], 2)
        for text in ("2 skipped, 2 binaries skipped", "1 skipped, 1 binary skipped", "1 skipped"):
            log.write_text(text)
            with self.assertRaises(ValueError):
                support.admit_junit(path, log, pair)
        log.write_text("1 skipped, 2 binaries skipped")
        for bad in (pair["selected"][:1], [pair["selected"][0]] * 2):
            ET.ElementTree(xml(bad)).write(path)
            with self.assertRaises(ValueError):
                support.admit_junit(path, log, pair)
        for tag in ("failure", "skipped", "flakyFailure"):
            root = xml(pair["selected"])
            ET.SubElement(next(root.iter("testcase")), tag)
            ET.ElementTree(root).write(path)
            with self.assertRaises(ValueError):
                support.admit_junit(path, log, pair)

    def test_release_lock_keeps_minimum_and_latest_and_pins_official_urls(self):
        lock = Path(support.__file__).with_name("exec_server_releases.json")
        (self.repo / "hia").mkdir()
        (self.repo / support.LOCK).write_bytes(lock.read_bytes())
        protocol = self.repo / support.PROTOCOL
        protocol.parent.mkdir(parents=True)
        protocol.write_text('pub const MINIMUM_SUPPORTED_CODEX_VERSION: &str = "0.145.0";\n')
        rows = support.load_releases(self.repo)
        self.assertEqual([row["version"] for row in rows], ["0.145.0", "0.178.0"])
        changed = json.loads(lock.read_text())
        changed["roles"][1]["download_url"] = "https://github.com/openai/codex/releases/latest/download/codex.tar.gz"
        (self.repo / support.LOCK).write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "URL or member"):
            support.load_releases(self.repo)

    def archive(self, member_type=tarfile.REGTYPE, name="codex-x86_64-unknown-linux-musl"):
        path = self.root / "synthetic.tar.gz"
        elf = b"\x7fELF\x02\x01" + b"\0" * 12 + b"\x3e\0" + b"synthetic"
        with tarfile.open(path, "w:gz") as bundle:
            member = tarfile.TarInfo(name)
            member.type = member_type
            member.size = len(elf) if member_type == tarfile.REGTYPE else 0
            member.linkname = "/outside" if member_type != tarfile.REGTYPE else ""
            bundle.addfile(member, io.BytesIO(elf) if member.size else None)
        row = {"binary_member": "codex-x86_64-unknown-linux-musl", "archive_bytes": path.stat().st_size,
               "archive_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        return row, path

    def test_pinned_archive_extracts_only_one_independent_regular_elf(self):
        row, path = self.archive()
        value = support.extract_release(row, path, self.root / "released")
        self.assertEqual(value["binary"]["mode"], 0o755)
        self.assertEqual((self.root / "released").stat().st_nlink, 1)

    def test_archive_digest_symlink_and_parent_paths_are_rejected(self):
        row, path = self.archive()
        row["archive_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "unverified"):
            support.extract_release(row, path, self.root / "bad1")
        for kind, name in ((tarfile.SYMTYPE, "codex-x86_64-unknown-linux-musl"),
                           (tarfile.REGTYPE, "../codex-x86_64-unknown-linux-musl")):
            row, path = self.archive(kind, name)
            with self.assertRaises(ValueError):
                support.extract_release(row, path, self.root / "bad2")


class OrchestrationControls(unittest.TestCase):
    """Real Run stages and fake tool processes; no Rust/release result is inferred."""

    setUp = SupportControls.setUp
    inventory_data = SupportControls.inventory_data
    write_inventory = SupportControls.write_inventory
    selections = SupportControls.selections

    def setup_run(self, *, current_fails=False, test_fails=False, corrupt=False):
        output = self.root / "output"
        output.mkdir()
        self.run = validate.Run(output)
        self.config = self.root / "nextest.toml"
        self.store = self.root / "store"
        self.config.write_text('[store]\ndir = ' + json.dumps(str(self.store)) + '\n')
        self.fakebin = self.root / "bin"
        self.fakebin.mkdir()
        full, pair, _ = self.selections()
        self.pair, self.full = pair, full
        current = self.root / "current"
        current.write_text("synthetic current fixture\n")
        current.chmod(0o755)
        self.current = current
        cargo = self.fakebin / "cargo"
        cargo.write_text('#!' + sys.executable + '\n' +
            'import os,sys\nfrom pathlib import Path\n' +
            'if sys.argv[1:3] == ["nextest","list"]:\n' +
            ' print(Path(os.environ["PAIR_JSON"] if "-E" in sys.argv else os.environ["FULL_JSON"]).read_text())\n' +
            'else: print("{}")\n')
        cargo.chmod(0o755)
        just = self.fakebin / "just"
        just.write_text('#!' + sys.executable + '\n' + r'''
import json,os,sys
from pathlib import Path
import xml.etree.ElementTree as ET
package=sys.argv[sys.argv.index('-p')+1]
data=json.loads(Path(os.environ['PAIR_JSON'] if '-E' in sys.argv else os.environ['FULL_JSON']).read_text())
ids=[]
if package=='codex-exec-server':
    for binary,suite in data['rust-suites'].items():
        ids.extend((binary,name) for name,case in suite['testcases'].items() if case['filter-match']=={'status':'matches'})
else: ids=[(package,'independent_owner')]
root=ET.Element('testsuites');suite=ET.SubElement(root,'testsuite',tests=str(len(ids)),failures='0',errors='0')
for binary,name in ids: ET.SubElement(suite,'testcase',classname=binary,name=name)
bad=package=='codex-exec-server' and os.environ.get('FAIL_TEST')=='1'
if bad: ET.SubElement(next(root.iter('testcase')),'failure');suite.set('failures','1')
path=Path(os.environ['JUNIT']);path.parent.mkdir(parents=True,exist_ok=True);ET.ElementTree(root).write(path)
with Path(os.environ['SEEN']).open('a') as stream:
    stream.write(json.dumps({'package':package,'argv':sys.argv,'current':os.environ.get('CODEX_TEST_CURRENT_CODEX'),'released':os.environ.get('CODEX_TEST_RELEASED_CODEX')})+'\n')
if '-E' in sys.argv: print('Starting 2 tests across 1 binary (1 test and 2 binaries skipped)\nSummary: 2 tests passed, 1 skipped',file=sys.stderr)
if package=='codex-exec-server' and os.environ.get('CORRUPT')=='1':
    Path(os.environ['CODEX_TEST_CURRENT_CODEX']).write_text('changed current bytes')
raise SystemExit(7 if bad else 0)
''')
        just.chmod(0o755)
        self.env = {**os.environ, "PATH": str(self.fakebin) + os.pathsep + os.environ.get("PATH", ""),
                    "FULL_JSON": full["record"]["path"], "PAIR_JSON": pair["record"]["path"],
                    "JUNIT": str(self.store / "local/junit.xml"), "SEEN": str(self.root / "seen.jsonl"),
                    "FAIL_TEST": str(int(test_fails)), "CORRUPT": str(int(corrupt)),
                    support.CURRENT_ENV: "/inherited/current", support.RELEASED_ENV: "/inherited/released"}
        pins = json.loads(Path(support.__file__).with_name("exec_server_releases.json").read_text())["roles"]
        source = {"inputs": [support.record(self.config)], "releases": pins, "native": False}
        def capture(*args):
            if current_fails:
                raise ValueError("synthetic current build rejection")
            return {"binary": support.record(current), "cargo_log": support.record(Path(args[1]))}
        def download(row, directory):
            directory.mkdir(parents=True)
            binary = directory / "codex"
            binary.write_text('#!' + sys.executable + '\nprint("codex-cli ' + row["version"] + '")\n')
            binary.chmod(0o755)
            archive = directory / "archive.original"
            archive.write_text("synthetic archive " + row["version"])
            return {"release": row, "binary": support.record(binary), "archive": support.record(archive)}
        self.patches = [patch.object(support, "source_binding", return_value=source),
                        patch.object(support, "capture_current", side_effect=capture),
                        patch.object(support, "download_release", side_effect=download)]
        for value in self.patches:
            value.start()
            self.addCleanup(value.stop)

    def execute(self):
        validate.owner_tests(self.run, self.repo,
            [{"package": support.PACKAGE}, {"package": "codex-independent"}], False,
            self.config, self.env, ())
        return {row["name"]: row for row in self.run.summary["stages"]}

    def test_three_layers_are_distinct_and_inherited_binary_env_is_cleared(self):
        self.setup_run()
        stages = self.execute()
        self.assertEqual(self.run.finish(), 0)
        seen = [json.loads(line) for line in (self.root / "seen.jsonl").read_text().splitlines()]
        actual = [row for row in seen if row["package"] == support.PACKAGE]
        self.assertEqual(len(actual), 3)
        self.assertNotEqual(actual[0]["current"], actual[0]["released"])
        self.assertEqual(actual[1]["current"], actual[1]["released"])
        self.assertNotEqual(actual[2]["released"], actual[0]["released"])
        self.assertTrue(all(row["current"] == str(self.current) for row in actual))
        self.assertEqual(stages['default-codex-independent']['status'], 'passed')
        self.assertEqual(self.run.summary['exec_version_coverage']['default']['layers']['current-smoke']['released_compatibility'], False)

    def test_current_support_failure_blocks_this_owner_but_next_owner_still_runs(self):
        self.setup_run(current_fails=True)
        stages = self.execute()
        self.assertEqual(stages['default-codex-exec-server']['status'], 'blocked')
        self.assertEqual(stages['default-codex-independent']['status'], 'passed')
        self.assertEqual(self.run.finish(), 1)

    def test_failed_product_junit_is_preserved_and_posthash_still_runs(self):
        self.setup_run(test_fails=True)
        stages = self.execute()
        self.assertEqual(stages['default-codex-exec-server']['returncode'], 7)
        self.assertEqual(stages['default-codex-exec-server']['status'], 'failed')
        self.assertEqual(stages['default-codex-exec-server-binary-posthash']['status'], 'passed')
        self.assertTrue((self.run.output / 'reports/default-codex-exec-server.xml').is_file())
        self.assertEqual(stages['default-codex-independent']['status'], 'passed')

    def test_changed_current_binary_is_a_failure_even_when_tests_pass(self):
        self.setup_run(corrupt=True)
        stages = self.execute()
        self.assertEqual(stages['default-codex-exec-server']['status'], 'passed')
        self.assertEqual(stages['default-codex-exec-server-binary-posthash']['status'], 'failed')
        self.assertEqual(self.run.finish(), 1)

    def test_identical_current_and_released_bytes_cannot_count_as_compatibility(self):
        self.setup_run()
        self.current.write_text('#!' + sys.executable + '\nprint("codex-cli 0.145.0")\n')
        stages = self.execute()
        self.assertEqual(stages['default-codex-exec-server-binary-admission']['status'], 'failed')
        self.assertEqual(stages['default-codex-exec-server']['status'], 'blocked')
        self.assertEqual(stages['default-codex-exec-server-current-smoke']['status'], 'passed')
        self.assertEqual(self.run.finish(), 1)


class RealNextestControls(unittest.TestCase):
    def test_real_nextest_counts_filtered_tests_and_whole_empty_binaries_separately(self):
        # This zero-dependency Rust fixture exercises actual nextest JSON and
        # colored output. It is not an Exec-server product or release receipt.
        # CI runs it unconditionally: a missing/broken tool must fail this gate.
        self.assertIsNotNone(shutil.which("cargo"), "this control requires the installed Cargo toolchain")
        self.assertIsNotNone(shutil.which("cargo-nextest"), "this control requires the installed nextest")
        with tempfile.TemporaryDirectory(prefix="exec-nextest-fixture-") as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            evidence = (Path(os.environ["RUNNER_TEMP"]) / "hia-exec-skew-nextest-control"
                        if "RUNNER_TEMP" in os.environ else root / "evidence")
            evidence.mkdir()
            cargo = ('[package]\nname="codex-exec-server"\nversion="0.0.0"\nedition="2021"\n'
                     'autotests=false\n[lib]\npath="lib.rs"\ndoctest=false\n'
                     '[[test]]\nname="relay"\npath="relay.rs"\n'
                     '[[test]]\nname="empty"\npath="empty.rs"\n[workspace]\n')
            sources = {"Cargo.toml": cargo, "lib.rs": "#[test] fn ordinary_unit_test() {}\n",
                       "empty.rs": "// An actual compiled empty test binary.\n",
                       "relay.rs": "mod version_skew {\n" + "".join(
                           "#[test] fn " + name.split("::")[-1] + "() {}\n" for name in support.TESTS)
                       + "}\n#[test] fn ordinary_relay_test() {}\n"}
            for name, text in sources.items():
                (source / name).write_text(text)
                (evidence / name).write_text(text)
            config = evidence / "nextest.toml"
            store = root / "nextest"
            config.write_text('[store]\ndir=' + json.dumps(str(store)) + '\n'
                              '[profile.default]\nslow-timeout={period="60s",terminate-after=1}\n'
                              '[profile.local]\ninherits="default"\n'
                              '[profile.local.junit]\npath="junit.xml"\n')
            repo = Path(__file__).resolve().parents[2]
            channel = tomllib.loads((repo / "codex-rs/rust-toolchain.toml").read_text())["toolchain"]["channel"]
            env = {**os.environ, "CARGO_TARGET_DIR": str(root / "target"), "CARGO_NET_OFFLINE": "true",
                   "CARGO_BUILD_JOBS": "1", "RUSTUP_TOOLCHAIN": channel}
            commands = []
            def execute(name, args):
                out, err = evidence / (name + ".stdout"), evidence / (name + ".stderr")
                command = [str(x) for x in args]
                with out.open("xb") as stdout, err.open("xb") as stderr:
                    completed = subprocess.run(command, cwd=source, env=env, stdout=stdout,
                                               stderr=stderr, timeout=180)
                commands.append({"name": name, "command": command, "returncode": completed.returncode,
                                 "stdout": support.record(out), "stderr": support.record(err)})
                self.assertEqual(completed.returncode, 0, err.read_text(errors="replace"))
                return out, err
            report = {"schema": "codex.hia.exec-nextest-control.v1", "status": "running",
                      "product_qualification": False, "rust_toolchain": channel, "commands": commands}
            try:
                execute("cargo-version", ["cargo", "--version"])
                version, _ = execute("nextest-version", ["cargo", "nextest", "--version"])
                self.assertEqual(version.read_text().split()[:2], ["cargo-nextest", "0.9.154"])
                execute("lockfile", ["cargo", "generate-lockfile", "--offline"])
                full_path, _ = execute("full", support.inventory_command(False, config))
                full = support.inventory(full_path)
                pair_path, _ = execute("pair", support.inventory_command(False, config, True))
                pair = support.inventory(pair_path, full)
                self.assertEqual(full["compiled_binary_ids"],
                                 sorted([support.PACKAGE, support.BINARY, support.PACKAGE + "::empty"]))
                self.assertEqual(len(full["selected"]), 4)
                self.assertEqual(full["empty_binary_ids"], [support.PACKAGE + "::empty"])
                self.assertEqual(full["skipped_binary_ids"], [])
                self.assertEqual(pair["reported_test_skip_count"], 1)
                self.assertEqual(pair["skipped_binary_ids"], [support.PACKAGE, support.PACKAGE + "::empty"])
                args = ["cargo", "nextest", "run", "--no-fail-fast", *validate.owner_command(
                    support.PACKAGE, False, config)[2:], "-E", support.PAIR_FILTER,
                    "--test-threads", "1", "--color", "always"]
                _, stderr = execute("actual-two-test-run", args)
                self.assertIn("\x1b[", stderr.read_text())
                junit = evidence / "junit.xml"
                shutil.copyfile(store / "local/junit.xml", junit)
                result = support.admit_junit(junit, stderr, pair)
                self.assertEqual(result["tests"], 2)
                report.update(status="passed", full=full, pair=pair, actual=result)
            except BaseException as error:
                report.update(status="failed", error=repr(error))
                raise
            finally:
                support.save(evidence / "report.json", report)


if __name__ == "__main__":
    unittest.main()
