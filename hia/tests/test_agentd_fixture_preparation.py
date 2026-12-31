import copy
from contextlib import nullcontext
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare_agentd_fixture_inputs as preparation
import agentd_fixture_inputs as fixture


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="afp-")
        self.root = Path(self.temp.name).resolve()
        self.output = self.root / "output"
        self.output.mkdir(mode=0o700)
        self.files = {"tokenizers/module_" + str(i) + ".py": ("# runtime " + str(i) + "\n").encode()
                      for i in range(25)}
        self.pins = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                     for name, raw in self.files.items()}

    def tearDown(self):
        self.temp.cleanup()

    def wheel(self, name="input.whl", mutation=None):
        path = self.root / name
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for item in sorted(preparation.METADATA_MEMBERS):
                archive.writestr(item, b"qualified-distribution-metadata\n")
            for index, (item, raw) in enumerate(self.files.items()):
                info = zipfile.ZipInfo(item)
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                if mutation and index == 0:
                    info, raw = mutation(info, raw)
                archive.writestr(info, raw)
        return path

    def wheel_pin(self, path):
        raw = path.read_bytes()
        return {**preparation.WHEEL, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def test_offline_wheel_requires_exact_pin_and_independent_physical_file(self):
        path = self.wheel()
        with patch.object(preparation, "WHEEL", self.wheel_pin(path)):
            raw, record = preparation.wheel_bytes(path)
            self.assertEqual(raw, path.read_bytes())
            self.assertEqual(record, fixture.observe(path)[1])
            linked = self.root / "linked.whl"
            linked.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "physical"):
                preparation.wheel_bytes(linked)
            path.write_bytes(raw + b"changed")
            with self.assertRaises(ValueError):
                preparation.wheel_bytes(path)

    def test_download_has_fixed_url_exact_size_hash_and_no_redirect(self):
        path = self.wheel()
        pin = self.wheel_pin(path)

        class Response(io.BytesIO):
            def geturl(self):
                return pin["url"]

        with patch.object(preparation, "WHEEL", pin), \
             patch.object(preparation.urllib.request, "urlopen", return_value=Response(path.read_bytes())) as opened:
            raw, origin = preparation.wheel_bytes()
            self.assertEqual(raw, path.read_bytes())
            self.assertIsNone(origin)
            opened.assert_called_once_with(pin["url"], timeout=60)
        for kind in ("redirect", "short", "long", "changed"):
            raw = path.read_bytes()
            if kind == "short":
                raw = raw[:-1]
            elif kind == "long":
                raw += b"x"
            elif kind == "changed":
                raw = bytes([raw[0] ^ 1]) + raw[1:]
            response = Response(raw)
            if kind == "redirect":
                response.geturl = lambda: "https://foreign.invalid/runtime.whl"
            with self.subTest(kind=kind), patch.object(preparation, "WHEEL", pin), \
                 patch.object(preparation.urllib.request, "urlopen", return_value=response), \
                 self.assertRaises(ValueError):
                preparation.wheel_bytes()

    def test_extracts_only_complete_pinned_runtime_without_installing_metadata(self):
        wheel = self.wheel()
        runtime = self.output / "runtime"
        records = preparation.extract_runtime(wheel, runtime, self.pins)
        self.assertEqual(set(records), set(self.pins))
        self.assertEqual(fixture.tree(runtime, self.pins)["files"], sorted(self.pins))
        self.assertFalse((runtime / "tokenizers-0.22.1.dist-info").exists())
        for name, record in records.items():
            self.assertEqual({key: record[key] for key in ("bytes", "sha256")}, self.pins[name])
            self.assertEqual(record["mode"], 0o400)
            self.assertEqual((runtime / name).stat().st_nlink, 1)

    def test_bad_wheel_population_links_and_runtime_bytes_fail_before_use(self):
        for kind in ("traversal", "symlink", "changed", "missing", "extra", "duplicate"):
            def mutate(info, raw):
                if kind == "traversal":
                    info.filename = "../escape.py"
                elif kind == "symlink":
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                elif kind == "changed":
                    raw = b"x" * len(raw)
                elif kind == "missing":
                    info.filename = "tokenizers/missing-original.py"
                return info, raw
            path = self.wheel(kind + ".whl", mutate)
            if kind in ("extra", "duplicate"):
                with zipfile.ZipFile(path, "a") as archive:
                    name = "tokenizers/extra.py" if kind == "extra" else "tokenizers/module_0.py"
                    with self.assertWarns(UserWarning) if kind == "duplicate" else nullcontext():
                        archive.writestr(name, b"extra")
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                preparation.extract_runtime(path, self.output / kind, self.pins)
            self.assertFalse((self.root / "escape.py").exists())

    def test_original_engine_gate_rejects_incomplete_or_overclaimed_reports(self):
        original = {"schema": "hepta.generation-tokenizer-real-engine-tests.v1", "passed": True,
                    "skip_count": 0, "production_model_binding_qualified": False,
                    "invalid_payload_cases": 2, "real_engine_cases": [{} for _ in range(7)],
                    "binding": {"actual": "engine"}}
        self.assertEqual(preparation.engine_report(fixture.encoded(original)), original)
        changes = {"passed": False, "skip_count": 1, "production_model_binding_qualified": True,
                   "invalid_payload_cases": 1, "real_engine_cases": [{} for _ in range(6)], "binding": None}
        for key, value in changes.items():
            changed = {**original, key: value}
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "incomplete"):
                preparation.engine_report(fixture.encoded(changed))

    def test_environment_publication_binds_same_private_base_and_rejects_injection(self):
        path = self.root / "github-env"
        path.write_text("EXISTING=value\n")
        values = {fixture.INPUT_ENV: str(self.root / "QUALIFICATION_INPUT.json"),
                  fixture.SHA_ENV: "1" * 64, fixture.SOCKET_ENV: str(self.root),
                  preparation.TEMP_ENV: str(self.root)}
        preparation.publish_environment(path, values)
        rows = dict(line.split("=", 1) for line in path.read_text().splitlines())
        self.assertEqual(rows, {"EXISTING": "value", **values})
        for mutation in ({fixture.INPUT_ENV: "path\nINJECTED=true"},
                         {preparation.TEMP_ENV: "/different-filesystem"}):
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                preparation.publish_environment(path, {**values, **mutation})
            self.assertEqual(path.read_bytes(), before)
        link = self.root / "linked-env"
        link.symlink_to(path)
        with self.assertRaisesRegex(ValueError, "physical"):
            preparation.publish_environment(link, values)

    def test_failed_preparation_never_appends_github_environment(self):
        path = self.root / "github-env"
        path.write_bytes(b"")
        with patch.object(preparation, "prepare", side_effect=ValueError("original engine gate failed")), \
             self.assertRaisesRegex(ValueError, "engine gate failed"):
            preparation.main(["--output", str(self.output / "new"), "--socket-parent", str(self.root),
                              "--github-env", str(path)])
        self.assertEqual(path.read_bytes(), b"")

    def test_archive_retains_modes_all_bytes_and_rejects_tampering(self):
        entries = {}
        for name, raw in (("python", b"executable-input"), ("runtime/tokenizers/unit.py", b"runtime-input")):
            entries[name] = fixture.copy_input(raw, self.output / name, executable=name == "python")
        record = preparation.freeze_archive(self.output, entries)
        preparation.verify_archive(Path(record["path"]), entries)
        with tarfile.open(record["path"]) as archive:
            self.assertEqual({member.name: member.mode for member in archive},
                             {name: row["mode"] for name, row in entries.items()})
        changed = copy.deepcopy(entries)
        changed["python"]["sha256"] = "2" * 64
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            preparation.verify_archive(Path(record["path"]), changed)
        changed = copy.deepcopy(entries)
        changed["runtime/tokenizers/missing.py"] = changed["python"]
        with self.assertRaisesRegex(ValueError, "incomplete"):
            preparation.verify_archive(Path(record["path"]), changed)

    def test_ci_prepares_inputs_before_owner_tests_and_retains_the_replay_closure(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/hia-native.yml"
        text = path.read_text()
        self.assertLess(text.index("Prepare actual Agentd qualification inputs"), text.index("Test validation orchestration"))
        self.assertIn("temporary.mkdir(mode=0o700)", text)
        self.assertIn("--socket-parent \"${{ runner.temp }}\"", text)
        self.assertIn('--github-env "$GITHUB_ENV"', text)
        self.assertIn("python3 hia/tests/test_agentd_fixture_preparation.py", text)
        retained = text[text.index("name: Retain compact qualification evidence"):]
        self.assertIn("hia-agentd-inputs-${{ matrix.consumer_mode }}-${{ github.run_id }}-${{ github.run_attempt }}/", retained)


if __name__ == "__main__":
    unittest.main(verbosity=2)
