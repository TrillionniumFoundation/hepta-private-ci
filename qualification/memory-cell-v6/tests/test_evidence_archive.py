"""Exercise both local evidence transport locations through the public CLI."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "tools" / "evidence_archive.py"


class EvidenceArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix="memory-v6-archive-fixture-")
        cls.root = Path(cls.fixture.name)
        source = cls.root / "source"
        (source / "nested").mkdir(parents=True)
        cls.contents = {
            "run/records.json": b'{"result": "failed-quality-gate"}\n',
            "run/nested/payload.bin": bytes(range(256)),
        }
        for name, payload in cls.contents.items():
            (source / name.removeprefix("run/")).write_bytes(payload)
        specification = cls.root / "specification.json"
        specification.write_text(json.dumps({"run": str(source)}))
        cls.index = cls.root / "transport" / "ARCHIVE.json"
        packed = subprocess.run(
            [
                sys.executable,
                str(TOOL),
                "pack",
                "--specification",
                str(specification),
                "--index",
                str(cls.index),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        cls.manifest = json.loads(cls.index.read_text())
        if json.loads(packed.stdout)["file_count"] != len(cls.contents):
            raise AssertionError("fixture packing omitted files")

    @classmethod
    def tearDownClass(cls):
        cls.fixture.cleanup()

    def setUp(self):
        self.case = tempfile.TemporaryDirectory(prefix="case-", dir=self.root)
        self.directory = Path(self.case.name)
        self.local_index = self.directory / "index" / "ARCHIVE.json"
        self.local_index.parent.mkdir()
        shutil.copyfile(self.index, self.local_index)
        self.parts = self.directory / "external-parts"
        self.parts.mkdir()
        for part in self.manifest["parts"]:
            shutil.copyfile(self.index.parent / part["path"], self.parts / part["path"])
        self.output = self.directory / "restored"

    def tearDown(self):
        self.case.cleanup()

    def run_unpack(self, parts_directory=None):
        command = [
            sys.executable,
            str(TOOL),
            "unpack",
            "--index",
            str(self.local_index),
            "--output",
            str(self.output),
        ]
        if parts_directory is not None:
            command += ["--parts-directory", str(parts_directory)]
        return subprocess.run(
            command, cwd=self.directory, capture_output=True, text=True, check=False
        )

    def place_default_parts(self):
        for part in self.manifest["parts"]:
            shutil.copyfile(
                self.parts / part["path"], self.local_index.parent / part["path"]
            )

    def assert_restored(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "verified_files": len(self.contents),
                "archive_sha256": self.manifest["archive"]["sha256"],
                "output": str(self.output),
            },
        )
        actual = {
            path.relative_to(self.output).as_posix(): path.read_bytes()
            for path in self.output.rglob("*")
            if path.is_file()
        }
        self.assertEqual(actual, self.contents)

    def assert_rejected(self, result, message):
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(message, result.stderr)

    def rewrite_manifest(self, mutate):
        manifest = json.loads(self.local_index.read_text())
        mutate(manifest)
        self.local_index.write_text(json.dumps(manifest))

    def test_default_directory_remains_compatible(self):
        self.place_default_parts()
        self.assert_restored(self.run_unpack())

    def test_external_directory_works_without_adjacent_parts(self):
        self.assert_restored(self.run_unpack(self.parts))

    def test_explicit_relative_directory_is_resolved_from_caller(self):
        self.assert_restored(self.run_unpack(Path("external-parts")))

    def test_missing_external_part_does_not_fall_back_to_default(self):
        self.place_default_parts()
        (self.parts / self.manifest["parts"][0]["path"]).unlink()
        self.assert_rejected(self.run_unpack(self.parts), "FileNotFoundError")
        self.assertEqual(list(self.output.rglob("*")), [])

    def test_corrupt_external_part_does_not_fall_back_to_default(self):
        self.place_default_parts()
        part = self.parts / self.manifest["parts"][0]["path"]
        payload = bytearray(part.read_bytes())
        payload[0] ^= 1
        part.write_bytes(payload)
        self.assert_rejected(
            self.run_unpack(self.parts), "transport part integrity failure"
        )
        self.assertEqual(list(self.output.rglob("*")), [])

    def test_complete_archive_digest_is_still_required(self):
        self.rewrite_manifest(
            lambda manifest: manifest["archive"].update(sha256="0" * 64)
        )
        self.assert_rejected(
            self.run_unpack(self.parts), "complete archive integrity failure"
        )
        self.assertEqual(list(self.output.rglob("*")), [])

    def test_member_length_is_still_required(self):
        self.rewrite_manifest(
            lambda manifest: manifest["files"]["run/records.json"].update(bytes=999)
        )
        self.assert_rejected(
            self.run_unpack(self.parts), "archive member length differs"
        )

    def test_member_digest_is_still_required(self):
        self.rewrite_manifest(
            lambda manifest: manifest["files"]["run/records.json"].update(
                sha256="0" * 64
            )
        )
        self.assert_rejected(
            self.run_unpack(self.parts), "extracted file identity differs"
        )

    def test_manifest_member_set_is_still_required(self):
        self.rewrite_manifest(
            lambda manifest: manifest["files"].pop("run/records.json")
        )
        self.assert_rejected(
            self.run_unpack(self.parts), "unexpected or unsafe archive member"
        )

    def test_transport_part_basename_validation_is_preserved(self):
        self.rewrite_manifest(
            lambda manifest: manifest["parts"][0].update(path="../outside.part")
        )
        self.assert_rejected(self.run_unpack(self.parts), "invalid transport part path")

    def test_existing_output_is_rejected_without_overwrite(self):
        self.output.mkdir()
        sentinel = self.output / "keep"
        sentinel.write_bytes(b"existing output")
        self.assert_rejected(
            self.run_unpack(self.parts),
            "invalid archive schema or output already exists",
        )
        self.assertEqual(sentinel.read_bytes(), b"existing output")


if __name__ == "__main__":
    unittest.main()
