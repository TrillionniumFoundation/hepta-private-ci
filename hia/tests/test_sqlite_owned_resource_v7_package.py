"""Actual file and GNU linker controls; production resource tests are separate."""
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlite_owned_resource_v7_package as A
import sqlite_owned_resource_v7_producer as P


class PackageInputs(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.package = self.root / "moved"
        self.package.mkdir()
        self.source = self.package / "archive.a"
        self.source.write_bytes(b"original archive fixture")
        self.source.chmod(0o600)

    def test_real_relocation_binds_the_new_location(self):
        origin = self.root / "original-location"
        expected = {**P.regular(self.source), "path": str(origin / self.source.name)}
        run = A.Admission(self.package)
        self.assertEqual(run.relocated(expected, origin), self.source)
        self.source.write_bytes(b"changed archive fixture")
        with self.assertRaisesRegex(ValueError, "changed after admission"):
            run.unchanged()

    def test_file_changed_between_relocation_observation_and_capture_is_rejected(self):
        origin = self.root / "original-location"
        expected = {**P.regular(self.source), "path": str(origin / self.source.name)}
        actual_regular = P.regular
        changed = False

        def mutate_after_observation(path):
            nonlocal changed
            result = actual_regular(path)
            if Path(path) == self.source and not changed:
                changed = True
                self.source.write_bytes(b"later unadmitted archive")
            return result

        with patch.object(P, "regular", side_effect=mutate_after_observation), \
                self.assertRaisesRegex(ValueError, "changed before package input capture"):
            A.Admission(self.package).relocated(expected, origin)
        self.assertTrue(changed)

    def test_previously_admitted_mode_is_required_for_archive_retention(self):
        run = A.Admission(self.package)
        run.read(self.source)
        destination = self.root / "copied.a"
        self.source.chmod(0o700)
        with self.assertRaisesRegex(ValueError, "changed before read"):
            P.retain(self.source, destination, run.inputs[str(self.source)])
        self.assertFalse(destination.exists())
        self.source.chmod(0o600)
        P.retain(self.source, destination, run.inputs[str(self.source)])
        self.assertEqual(destination.read_bytes(), self.source.read_bytes())
        self.assertNotEqual(destination.stat().st_ino, self.source.stat().st_ino)

    def test_relocated_path_cannot_escape_original_package(self):
        origin = self.root / "original-location"
        expected = P.regular(self.source)
        with self.assertRaisesRegex(ValueError, "escapes its original root"):
            A.Admission(self.package).relocated(expected, origin)


class StaticArchive(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.tools = {}
        for name in ("gcc", "ld", "nm", "objcopy", "ar"):
            executable = shutil.which(name)
            self.assertIsNotNone(executable, "GNU control requires " + name)
            self.tools[name] = Path(executable).resolve(strict=True)
        self.build = P.Build(self.root)
        self.header = self.root / "api.h"
        self.header.write_text("#include <stdint.h>\n"
                               "uint64_t hso7_abi_probe(unsigned);\n"
                               "const char *hso7_sqlite_version(void);\n")
        source = self.root / "primary.c"
        source.write_text('#include "api.h"\n'
                          'const char *sqlite3_fixture_version(void) { return "private-fixture"; }\n'
                          'const char *hso7_sqlite_version(void) { return sqlite3_fixture_version(); }\n'
                          'uint64_t hso7_abi_probe(unsigned i) { return i == 0 ? 7 : UINT64_MAX; }\n')
        original = self.root / "primary.o"
        self.build.command("compile-primary-fixture", [self.tools["gcc"], "-std=c11", "-O0",
                         "-fPIC", "-c", source, "-o", original])
        self.contract = {"cargo_static": {
            "archive": "libhepta_sqlite_owned_v7.a", "member": "sqlite-owned-resource-v7.o",
            "object_link": "gnu-ld-r", "localization": "defined-private-symbols-only",
            "archive_backend": "gnu-ar-crsD", "system_libraries": ["pthread", "dl", "m"],
        }, "hia": {"abi_probe": [7, 18446744073709551615]}}
        manifest = {"header": self.header.name,
                    "public_exports": ["hso7_abi_probe", "hso7_sqlite_version"]}
        native = self.root / "native"; native.mkdir()
        self.package = P.static_package(self.build, self.tools, [original], native,
                                        manifest, self.contract, self.root)

    def test_actual_link_keeps_private_and_external_sqlite_symbols_distinct(self):
        secondary = self.root / "secondary.c"
        secondary.write_text('#include "api.h"\n#include <stdio.h>\n'
                             'const char *sqlite3_fixture_version(void) { return "external-fixture"; }\n'
                             'int main(void) { puts(sqlite3_fixture_version()); '
                             'puts(hso7_sqlite_version()); return 0; }\n')
        executable = self.root / "coexist"
        self.build.command("link-coexisting-fixtures", [self.tools["gcc"], "-std=c11", "-O0",
                         secondary, self.package["archive"]["path"], "-o", executable])
        result = self.build.command("run-coexisting-fixtures", [executable], timeout=10)
        self.assertEqual(Path(result["stdout"]["path"]).read_text().splitlines(),
                         ["external-fixture", "private-fixture"])
        result = self.build.command("run-static-abi-fixture", [self.package["runtime_probe"]["path"]],
                                  timeout=10)
        self.assertEqual(Path(result["stdout"]["path"]).read_text().splitlines(),
                         ["7 18446744073709551615", "private-fixture"])
        self.build.check_inputs()

    def test_every_retained_static_output_rejects_byte_drift_before_execution(self):
        for role in ("archive", "member", "runtime_probe"):
            with self.subTest(role=role):
                path = Path(self.package[role]["path"])
                original = path.read_bytes()
                try:
                    modified = bytearray(original); modified[-1] ^= 1
                    path.write_bytes(modified)
                    with self.assertRaisesRegex(ValueError, "input changed during build"):
                        self.build.check_inputs()
                finally:
                    path.write_bytes(original)
                self.build.check_inputs()

    def test_retained_static_output_mode_drift_is_rejected(self):
        path = Path(self.package["archive"]["path"])
        before = stat.S_IMODE(path.stat().st_mode)
        path.chmod(before ^ stat.S_IXUSR)
        with self.assertRaisesRegex(ValueError, "input changed during build"):
            self.build.check_inputs()


if __name__ == "__main__":
    unittest.main()
