"""Admission and actual host-boundary controls; no product qualification."""
import copy
import ctypes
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
import unittest
from unittest.mock import patch
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlite_owned_resource_v7_producer as P


class ProducerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / "source"; self.source.mkdir()
        self.files = {"policy.hepta": b"HIA fixture; never executed\n",
            "native/api.h": b"int hso7_abi_probe(void);\nint hso7_sqlite_version(void);\n",
            "native/adapter.c": b"int adapter(void) { return 0; }\n",
            "native/extension.c": b"int extension(void) { return 0; }\n"}
        self.files["source.json"] = json.dumps({"source": "policy.hepta",
            "bytes": len(self.files["policy.hepta"]),
            "sha256": hashlib.sha256(self.files["policy.hepta"]).hexdigest()}).encode()
        for name, raw in self.files.items():
            path = self.source / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        self.manifest = {"schema": P.SOURCE_SCHEMA,
            "files": {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                      for name, raw in self.files.items()},
            "policy": "policy.hepta", "policy_record": "source.json", "header": "native/api.h",
            "c_sources": ["native/adapter.c"], "sqlite_extensions": ["native/extension.c"],
            "public_exports": ["hso7_abi_probe", "hso7_sqlite_version"]}
        self.manifest_path = self.root / "source-manifest.json"
        self.write_manifest(self.manifest)

    def write_manifest(self, value):
        self.manifest_path.write_text(json.dumps(value))

    def test_sources_admit_then_actual_byte_and_inventory_drift_fail(self):
        manifest, observed, _ = P.admit_sources(self.source, self.manifest_path)
        self.assertEqual(manifest, self.manifest); self.assertEqual(set(observed), set(self.files))
        path = self.source / "native/adapter.c"; path.write_bytes(b"changed source\n")
        with self.assertRaisesRegex(ValueError, "source bytes differ"):
            P.admit_sources(self.source, self.manifest_path)
        path.write_bytes(self.files["native/adapter.c"])
        (self.source / "unregistered.c").write_text("int extra;\n")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            P.admit_sources(self.source, self.manifest_path)

    def test_transient_read_cannot_publish_unadmitted_copy(self):
        source = self.source / "native/adapter.c"
        expected = P.regular(source)
        copied = self.root / "retained.c"
        real_read = Path.read_bytes
        def transient(path):
            return b"transient unadmitted body" if path == source else real_read(path)
        with patch.object(Path, "read_bytes", transient), self.assertRaisesRegex(ValueError, "read bytes differ"):
            P.retain(source, copied, expected)
        self.assertFalse(copied.exists())
        self.assertEqual(P.regular(source), expected)
        actual = P.retain(source, copied, expected)
        self.assertEqual({key: actual[key] for key in ("bytes", "sha256", "mode")},
                         {key: expected[key] for key in ("bytes", "sha256", "mode")})
        self.assertNotEqual(source.stat().st_ino, copied.stat().st_ino)

    def test_each_c_source_has_exactly_one_translation_unit(self):
        for change in (lambda m: m["c_sources"].append("native/extension.c"),
                       lambda m: m.update(sqlite_extensions=[]),
                       lambda m: m["c_sources"].append("not-present.c")):
            manifest = copy.deepcopy(self.manifest); change(manifest); self.write_manifest(manifest)
            with self.assertRaises(ValueError):
                P.admit_sources(self.source, self.manifest_path)

    def test_symlinks_hardlinks_and_ambiguous_manifest_fail(self):
        original = self.source / "native/adapter.c"; elsewhere = self.root / "elsewhere.c"
        original.rename(elsewhere); original.symlink_to(elsewhere)
        with self.assertRaisesRegex(ValueError, "symlink"):
            P.admit_sources(self.source, self.manifest_path)
        original.unlink(); os.link(elsewhere, original)
        with self.assertRaisesRegex(ValueError, "independent regular"):
            P.admit_sources(self.source, self.manifest_path)
        original.unlink(); elsewhere.rename(original)
        self.manifest_path.write_text('{"schema":"first","schema":"second"}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            P.admit_sources(self.source, self.manifest_path)

    def test_policy_and_header_are_independently_bound(self):
        manifest = copy.deepcopy(self.manifest); manifest["public_exports"].append("hso7_unknown")
        self.write_manifest(manifest)
        with self.assertRaisesRegex(ValueError, "header differs"):
            P.admit_sources(self.source, self.manifest_path)
        raw = json.dumps({"source": "policy.hepta", "bytes": 1, "sha256": "0" * 64}).encode()
        (self.source / "source.json").write_bytes(raw)
        manifest = copy.deepcopy(self.manifest)
        manifest["files"]["source.json"] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.write_manifest(manifest)
        with self.assertRaisesRegex(ValueError, "policy record differs"):
            P.admit_sources(self.source, self.manifest_path)

    def test_cargo_version_duplicate_and_bundled_flag_drift_fail(self):
        lock = self.root / "Cargo.lock"
        row = {"name": "libsqlite3-sys", "version": "0.39.1", "source": "fixture-registry", "checksum": "1" * 64}
        text = "[[package]]\n" + "".join(key + " = " + json.dumps(value) + "\n" for key, value in row.items())
        lock.write_text(text); self.assertEqual(P.admit_sqlite_lock(lock, row), row)
        for value in (text.replace('"0.39.1"', '"0.39.2"'), text + text):
            lock.write_text(value)
            with self.assertRaisesRegex(ValueError, "frozen Cargo.lock"):
                P.admit_sqlite_lock(lock, row)
        path = self.root / "build.rs"
        path.write_text('cfg.file(&source).flag("-DONE").flag("-DTWO").warnings(false);')
        expected = ["-DONE", "-DTWO", "-DHAVE_LOCALTIME_R"]
        self.assertEqual(P.sqlite_flags(path, expected), expected)
        path.write_text('cfg.file(&source).flag("-DTWO").warnings(false);')
        with self.assertRaisesRegex(ValueError, "bundled flags differ"):
            P.sqlite_flags(path, expected)

    def test_archive_rejects_duplicate_link_missing_and_changed_members(self):
        expected = {"name": "fixture", "version": "1", "member_sha256": {
            "sqlite3.c": hashlib.sha256(b"original").hexdigest()}, "retained_optional_members": []}
        variants = [([("sqlite3.c", b"original", "file")], True),
                    ([("sqlite3.c", b"original", "file")] * 2, False),
                    ([("sqlite3.c", b"", "link")], False),
                    ([("other.c", b"original", "file")], False),
                    ([("sqlite3.c", b"different", "file")], False)]
        for index, (members, success) in enumerate(variants):
            crate = self.root / "fixture.crate"
            with tarfile.open(crate, "w:gz") as stream:
                for name, raw, kind in members:
                    item = tarfile.TarInfo("fixture-1/" + name)
                    if kind == "file":
                        item.size = len(raw); stream.addfile(item, io.BytesIO(raw))
                    else:
                        item.type = tarfile.SYMTYPE; item.linkname = "outside"; stream.addfile(item)
            contract = {**expected, "checksum": hashlib.sha256(crate.read_bytes()).hexdigest()}
            output = self.root / ("sqlite-" + str(index))
            if success:
                result = P.extract_sqlite(crate, output, contract)
                self.assertEqual((output / "sqlite3.c").read_bytes(), b"original")
                self.assertEqual(set(result), {"sqlite3.c"})
                with self.assertRaisesRegex(ValueError, "checksum differs"):
                    P.extract_sqlite(crate, self.root / "wrong", {**contract, "checksum": "0" * 64})
            else:
                with self.assertRaises(ValueError):
                    P.extract_sqlite(crate, output, contract)

    def test_real_extension_uses_same_translation_unit_private_type(self):
        compiler = shutil.which("gcc"); self.assertIsNotNone(compiler)
        sqlite = self.root / "sqlite.c"
        sqlite.write_text("struct Private { int value; }; static struct Private held = {41};\n")
        extension = self.root / "extension.c"
        extension.write_text("int read_private(void) { return held.value + 1; }\n")
        unit = self.root / "unit.c"
        unit.write_bytes(P.translation_unit(self.root, sqlite, ["extension.c"]))
        library = self.root / "fixture.so"
        subprocess.run([compiler, "-shared", "-fPIC", str(unit), "-o", str(library)],
                       check=True, capture_output=True, timeout=10)
        observed = ctypes.CDLL(str(library))
        observed.read_private.argtypes = []; observed.read_private.restype = ctypes.c_int
        self.assertEqual(observed.read_private(), 42)
        bad = subprocess.run([compiler, "-c", str(extension), "-o", str(self.root / "bad.o")],
                             capture_output=True, timeout=10)
        self.assertNotEqual(bad.returncode, 0); self.assertIn(b"held", bad.stderr)

    def test_actual_failed_and_timed_out_commands_preserve_outcomes(self):
        output = self.root / "commands"; output.mkdir(); run = P.Build(output)
        with self.assertRaisesRegex(ValueError, "command failed"):
            run.command("nonzero", [sys.executable, "-c", "raise SystemExit(17)"])
        self.assertEqual(run.report["commands"][-1]["returncode"], 17)
        with self.assertRaisesRegex(ValueError, "command failed"):
            run.command("deadline", [sys.executable, "-c", "import time; time.sleep(60)"], timeout=0.05)
        row = run.report["commands"][-1]
        self.assertTrue(row["timed_out"]); self.assertTrue(row["owned_group_cleanup_complete"])
        self.assertLess(row["elapsed_seconds"], 4)

    def test_archive_bytes_modes_and_retained_input_drift(self):
        output = self.root / "evidence"; output.mkdir()
        source = output / "native.bin"; source.write_bytes(b"native evidence"); source.chmod(0o500)
        run = P.Build(output); run.remember(source)
        seal = run.seal("captured.zip", [source]); report = json.loads(Path(seal["path"]).read_text())
        self.assertTrue(report["all_bytes_modes_read_back"])
        with zipfile.ZipFile(report["archive"]["path"]) as archive:
            self.assertEqual(archive.read("native.bin"), b"native evidence")
            self.assertEqual(archive.getinfo("native.bin").external_attr >> 16 & 0o777, 0o500)
        source.chmod(0o600); source.write_bytes(b"changed native evidence")
        with self.assertRaisesRegex(ValueError, "input changed"):
            run.check_inputs()


if __name__ == "__main__":
    unittest.main()
