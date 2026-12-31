import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agentd_fixture_inputs as fixture
import qualification_custody as custody
import qualification_transport as transport


def make_inputs(root, socket_base=None):
    """Small physical inputs for custody tests; producer execution is mocked."""
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    repo, incoming, output = root / "repo", root / "incoming", root / "output"
    for path in (repo / "scripts", incoming / "scripts", incoming / "runtime/tokenizers",
                 incoming / "assets", output, root / "tmp"):
        path.mkdir(parents=True, mode=0o700, exist_ok=True)
    runtime_files = {}
    for index in range(25):
        name = "tokenizers/module_" + str(index) + ".py"
        path = incoming / "runtime" / name
        path.write_text("# pinned test input " + str(index) + "\n")
        record = fixture.observe(path)[1]
        runtime_files[name] = {key: record[key] for key in ("bytes", "sha256")}
    scripts = {fixture.SCRIPTS[0]: b"# current producer\n", fixture.SCRIPTS[1]: b"# current helper\n",
               fixture.SCRIPTS[2]: fixture.encoded({"schema": "hepta.exact-tokenizer-pins.v1",
                                                   "runtime_files": runtime_files})}
    for name, raw in scripts.items():
        (repo / "scripts" / name).write_bytes(raw)
        (incoming / "scripts" / name).write_bytes(raw)
    assets = {}
    for name in fixture.ASSETS:
        path = incoming / "assets" / name
        path.write_bytes(b'{"qualification":true}\n')
        record = fixture.observe(path)[1]
        assets[name] = {key: record[key] for key in ("bytes", "sha256")}
    manifest = incoming / "assets/generation-manifest.json"
    manifest.write_bytes(fixture.encoded({"assets": assets}))
    python = incoming / "python"
    shutil.copyfile(Path(sys.executable).resolve(strict=True), python)
    python.chmod(0o500)
    doc = {"schema": fixture.INPUT_SCHEMA, "qualification_only": True,
           "runtime": {"python": str(python), "python_sha256": fixture.observe(python)[1]["sha256"],
                       "producer": str(incoming / "scripts" / fixture.SCRIPTS[0]),
                       "runtime_root": str(incoming / "runtime"), "artifact_root": str(incoming / "assets"),
                       "manifest": str(manifest)},
           "selection": {"provider_id": "qualification-real-engine", "model": "synthetic-causal-bpe",
                         "revision": "1" * 40, "manifest_sha256": fixture.observe(manifest)[1]["sha256"],
                         "counting_profile_sha256": "2" * 64},
           "binding": {"schema": "hepta.generation-tokenizer-observation.v1", "observed": "current"},
           "assets": assets}
    path = incoming / "input.json"
    path.write_bytes(fixture.encoded(doc))
    environment = {fixture.INPUT_ENV: str(path), fixture.SHA_ENV: fixture.observe(path)[1]["sha256"],
                   fixture.SOCKET_ENV: os.environ.get(fixture.SOCKET_ENV, str(socket_base or root)),
                   "TMPDIR": str(root / "tmp")}
    return repo, environment, output, doc


def prepare_mocked(repo, environment, output, doc, prefix="owner", binding=None):
    def run(command, **kwargs):
        if "inspect" in command:
            raw = fixture.encoded(doc["binding"] if binding is None else binding)
        else:
            raw = fixture.encoded({"sys_version": "unit fixture", "sys_prefix": "/host/python",
                "sys_base_prefix": "/host/python", "sys_executable": command[0],
                "platform": "unit fixture", "machine": "unit fixture", "isolated": 1,
                "no_site": 1, "dont_write_bytecode": True})
        return subprocess.CompletedProcess(command, 0, raw, b"")
    with patch.object(fixture.subprocess, "run", side_effect=run):
        return fixture.prepare(repo, environment, output, prefix)


class FixtureInputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="afi-")
        self.root = Path(self.temp.name).resolve()
        self.repo, self.env, self.output, self.doc = make_inputs(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def prepare(self):
        return prepare_mocked(self.repo, self.env, self.output, self.doc)

    def test_missing_input_or_sha_cannot_prepare(self):
        for key in (fixture.INPUT_ENV, fixture.SHA_ENV):
            environment = dict(self.env)
            environment.pop(key)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "input and SHA256 are required"):
                prepare_mocked(self.repo, environment, self.output, self.doc)
        self.assertFalse((self.output / "agentd-fixture-inputs").exists())

    def test_wrong_input_hash_and_duplicate_fields_are_rejected(self):
        wrong = dict(self.env, **{fixture.SHA_ENV: "3" * 64})
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            prepare_mocked(self.repo, wrong, self.output, self.doc)
        path = Path(self.env[fixture.INPUT_ENV])
        path.write_bytes(path.read_bytes().replace(b'"qualification_only": true',
                                                   b'"qualification_only": true, "qualification_only": true'))
        self.env[fixture.SHA_ENV] = fixture.observe(path)[1]["sha256"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.prepare()

    def test_symlink_ancestor_and_hardlinked_input_are_rejected(self):
        link = self.root / "linked"
        link.symlink_to(self.root / "incoming", target_is_directory=True)
        wrong = dict(self.env, **{fixture.INPUT_ENV: str(link / "input.json")})
        with self.assertRaisesRegex(ValueError, "physical"):
            prepare_mocked(self.repo, wrong, self.output, self.doc)
        os.link(self.env[fixture.INPUT_ENV], self.root / "second-input")
        with self.assertRaisesRegex(ValueError, "independent"):
            self.prepare()

    def test_extra_runtime_file_is_rejected_even_if_not_executable(self):
        (Path(self.doc["runtime"]["runtime_root"]) / "tokenizers/extra.txt").write_text("extra")
        with self.assertRaisesRegex(ValueError, "unexpected inventory"):
            self.prepare()

    def test_current_source_and_actual_inspect_must_match(self):
        helper = Path(self.doc["runtime"]["producer"]).with_name(fixture.SCRIPTS[1])
        helper.write_text("# stale source\n")
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            self.prepare()
        helper.write_bytes((self.repo / "scripts" / fixture.SCRIPTS[1]).read_bytes())
        with self.assertRaisesRegex(ValueError, "inspect binding differs"):
            prepare_mocked(self.repo, self.env, self.output, self.doc, "next", {"stale": True})

    def test_complete_frozen_inputs_are_independent_and_replay_without_origins(self):
        original_environment = dict(self.env)
        record = self.prepare()
        self.assertEqual(record["pinned_input_files"], 34)
        self.assertEqual(len(record["files"]), 38)
        self.assertEqual(len(record["originals"]), 37)
        self.assertEqual(record["original_environment"], {key: original_environment[key]
                                                        for key in (fixture.INPUT_ENV, fixture.SHA_ENV)})
        self.assertNotEqual(self.env[fixture.INPUT_ENV], original_environment[fixture.INPUT_ENV])
        self.assertNotEqual(self.env[fixture.SHA_ENV], original_environment[fixture.SHA_ENV])
        for name, original in record["originals"].items():
            if name in record["files"]:
                self.assertNotEqual(original["identity"][:2], record["files"][name]["identity"][:2])
        post = fixture.recheck(record, self.env)
        transport = self.root / "transport"
        shutil.copytree(self.output, transport)
        (self.root / "incoming").rename(self.root / "retired-incoming")
        self.repo.rename(self.root / "retired-source")
        self.output.rename(self.root / "retired-output")
        self.assertEqual(fixture.replay(transport, record, post), {
            "pinned_input_files": 34, "retained_files": 38, "qualification_only": True})

    def test_posthash_rejects_original_or_frozen_mutation(self):
        for category in ("originals", "files"):
            repo, environment, output, doc = make_inputs(self.root / category, self.root)
            record = prepare_mocked(repo, environment, output, doc)
            expected = record[category]["python"]
            path = Path(expected["path"])
            raw = path.read_bytes()
            path.chmod(0o700)
            path.write_bytes(raw + b"changed")
            with self.subTest(category=category), self.assertRaises(ValueError):
                fixture.recheck(record, environment)
            path.write_bytes(raw)
            path.chmod(expected["mode"])
            # The restored content still has a different physical observation.
            with self.assertRaisesRegex(ValueError, "physical input changed"):
                fixture.recheck(record, environment)

    def test_equal_bytes_new_inode_and_runtime_environment_are_rejected(self):
        record = self.prepare()
        for key in record["environment"]:
            changed = dict(self.env, **{key: "foreign"})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "environment changed"):
                fixture.recheck(record, changed)
        path = Path(record["originals"]["python"]["path"])
        alternate = path.with_name("replacement")
        alternate.write_bytes(path.read_bytes())
        alternate.chmod(path.stat().st_mode & 0o777)
        alternate.replace(path)
        with self.assertRaisesRegex(ValueError, "physical input changed"):
            fixture.recheck(record, self.env)

    def test_socket_directory_is_private_probed_and_physically_bound(self):
        original_base = Path(self.env[fixture.SOCKET_ENV])
        record = self.prepare()
        socket_record = record["socket"]
        socket_path = Path(socket_record["path"])
        self.assertEqual(socket_path.stat().st_mode & 0o777, 0o700)
        self.assertEqual(socket_path.stat().st_dev, Path(self.env["TMPDIR"]).stat().st_dev)
        self.assertEqual(socket_record["successful_binds"], 4)
        self.assertEqual(socket_path.parent, original_base)
        self.assertEqual(list(socket_path.iterdir()), [])
        socket_path.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "0700"):
            fixture.recheck(record, self.env)

    def test_unprotected_or_too_long_socket_base_has_no_tmp_fallback(self):
        unprotected = self.root / "unprotected"
        unprotected.mkdir(mode=0o755)
        unprotected.chmod(0o755)
        self.assertEqual(unprotected.stat().st_mode & 0o777, 0o755)
        environment = dict(self.env, **{fixture.SOCKET_ENV: str(unprotected)})
        with self.assertRaisesRegex(ValueError, "0700"):
            fixture.prepare_socket(environment)
        long = self.root / ("long" * 15)
        long.mkdir(mode=0o700)
        environment[fixture.SOCKET_ENV] = str(long)
        with self.assertRaisesRegex(ValueError, "shorter"):
            fixture.prepare_socket(environment)
        self.assertEqual(environment[fixture.SOCKET_ENV], str(long))

    def test_replay_rejects_missing_changed_symlink_extra_and_metadata_only_inputs(self):
        record = self.prepare()
        post = fixture.recheck(record, self.env)
        for kind in ("missing", "changed", "symlink", "extra", "metadata-only"):
            transport = self.root / ("transport-" + kind)
            if kind != "metadata-only":
                shutil.copytree(self.output, transport)
                archive = transport / record["archive_relative"]
                archive.chmod(0o700)
                path = archive / "python"
                if kind == "extra":
                    (archive / "unexpected").write_text("extra")
                elif kind == "changed":
                    path.chmod(0o700)
                    path.write_bytes(b"changed executable")
                    path.chmod(0o500)
                else:
                    path.unlink()
                    if kind == "symlink":
                        path.symlink_to(record["files"]["python"]["path"])
            else:
                transport.mkdir()
            with self.subTest(kind=kind), self.assertRaises((ValueError, OSError)):
                fixture.replay(transport, record, post)

    def test_replay_rejects_dropped_file_receipts_and_qualification_relaxation(self):
        record = self.prepare()
        post = fixture.recheck(record, self.env)
        changed = copy.deepcopy(record)
        changed["files"].pop("runtime/tokenizers/module_0.py")
        with self.assertRaisesRegex(ValueError, "posthash differs"):
            fixture.replay(self.output, changed, post)
        changed = copy.deepcopy(record)
        changed["qualification_only"] = False
        with self.assertRaisesRegex(ValueError, "posthash differs"):
            fixture.replay(self.output, changed, post)

    def test_original_transport_archives_every_actual_fixture_file_and_mode(self):
        record = self.prepare()
        # Minimal source placeholders isolate the archive collector; source
        # admission has its separate original qualification custody tests.
        source_records = []
        for name in ("source.tar", "source-inventory.json"):
            path = self.output / name
            path.write_bytes(b"source-custody-unit-fixture")
            source_records.append(custody.identity(path))

        class Run:
            output = self.output
            summary = {"output_root": str(self.output), "cargo_targets": {},
                       "source_records": source_records,
                       "stages": [{"name": "support-freeze", "result": {"fixture_inputs": record}}]}

        result = transport.freeze(Run())
        expected = {str(Path(record["archive_relative"]) / name) for name in record["files"]}
        self.assertEqual(set(result["entries"]), expected | {"source.tar", "source-inventory.json"})
        self.assertTrue(result["all_members_read_back"])
        for name, row in record["files"].items():
            saved = result["entries"][str(Path(record["archive_relative"]) / name)]
            self.assertEqual(saved, {key: row[key] for key in ("path", "bytes", "sha256", "mode")})


if __name__ == "__main__":
    unittest.main(verbosity=2)
