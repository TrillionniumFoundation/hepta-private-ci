import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

import evidence_archive


def byte_identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class EvidenceArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.index = self.root / "ARCHIVE.json"
        self.archive = self.root / "whole.tar.xz"
        self.output = self.root / "restored"
        self.files = {
            "first.txt": b"first retained record\n",
            "nested/second.bin": b"\0second",
        }
        with tarfile.open(self.archive, "w:xz") as archive:
            for name, data in self.files.items():
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        data = self.archive.read_bytes()
        midpoint = len(data) // 2
        parts = []
        for number, content in enumerate((data[:midpoint], data[midpoint:])):
            name = f"archive.tar.xz.part{number:03}"
            (self.root / name).write_bytes(content)
            parts.append({"path": name, **byte_identity(content)})
        self.manifest = {
            "schema": "hepta.memory.v6.evidence-archive.v1",
            "archive": byte_identity(data),
            "parts": parts,
            "files": {
                name: byte_identity(content) for name, content in self.files.items()
            },
            "file_count": len(self.files),
            "uncompressed_file_bytes": sum(
                len(content) for content in self.files.values()
            ),
        }
        self.write_manifest(self.manifest)

    def write_manifest(self, manifest):
        self.index.write_text(json.dumps(manifest), encoding="utf-8")

    def unpack(self, archive=None):
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            if archive is None:
                evidence_archive.unpack(self.index, self.output)
            else:
                evidence_archive.unpack(self.index, self.output, archive=archive)
        return json.loads(captured.getvalue())

    def assert_no_partial_restore(self):
        self.assertFalse(self.output.exists())
        self.assertFalse(self.output.is_symlink())
        self.assertEqual(list(self.root.glob(".restored.restore-*")), [])

    def assert_restored(self, report):
        actual = {
            path.relative_to(self.output).as_posix(): path.read_bytes()
            for path in self.output.rglob("*")
            if path.is_file()
        }
        self.assertEqual(actual, self.files)
        self.assertEqual(report["verified_files"], len(self.files))
        self.assertEqual(report["archive_sha256"], self.manifest["archive"]["sha256"])
        self.assertEqual(list(self.root.glob(".restored.restore-*")), [])

    def test_legacy_two_argument_unpack_reads_parts(self):
        self.archive.unlink()
        self.assert_restored(self.unpack())

    def test_external_archive_works_after_all_parts_are_removed(self):
        for part in self.manifest["parts"]:
            (self.root / part["path"]).unlink()
        self.assert_restored(self.unpack(self.archive))

    def test_external_wrong_hash_does_not_fall_back_to_valid_parts(self):
        data = self.archive.read_bytes()
        self.archive.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        with self.assertRaisesRegex(ValueError, "complete archive integrity failure"):
            self.unpack(self.archive)
        self.assert_no_partial_restore()

    def test_external_wrong_length_cleans_staging(self):
        original = self.archive.read_bytes()
        for content in (original[:-1], original + b"unexpected bytes"):
            with self.subTest(length=len(content)):
                self.archive.write_bytes(content)
                with self.assertRaisesRegex(
                    ValueError, "complete archive integrity failure"
                ):
                    self.unpack(self.archive)
                self.assert_no_partial_restore()

    def test_missing_explicit_archive_does_not_fall_back(self):
        with self.assertRaises(FileNotFoundError):
            self.unpack(self.root / "missing.tar.xz")
        self.assert_no_partial_restore()

    def test_late_member_integrity_failure_allows_retry(self):
        corrupt = copy.deepcopy(self.manifest)
        corrupt["files"]["nested/second.bin"]["sha256"] = "0" * 64
        self.write_manifest(corrupt)
        with self.assertRaisesRegex(ValueError, "archive member integrity failure"):
            self.unpack(self.archive)
        self.assert_no_partial_restore()
        self.write_manifest(self.manifest)
        self.assert_restored(self.unpack(self.archive))

    def test_manifest_omitted_member_check_cleans_output(self):
        incomplete = copy.deepcopy(self.manifest)
        incomplete["files"]["absent.txt"] = byte_identity(b"missing")
        self.write_manifest(incomplete)
        with self.assertRaisesRegex(ValueError, "archive omitted evidence"):
            self.unpack(self.archive)
        self.assert_no_partial_restore()

    def test_corrupt_late_transport_part_does_not_leave_output(self):
        part = self.root / self.manifest["parts"][-1]["path"]
        data = part.read_bytes()
        part.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "transport part integrity failure"):
            self.unpack()
        self.assert_no_partial_restore()

    def test_preexisting_output_directory_is_unchanged(self):
        self.output.mkdir()
        sentinel = self.output / "keep.txt"
        sentinel.write_bytes(b"existing result")
        before = self.output.stat().st_ino
        with self.assertRaisesRegex(ValueError, "output already exists"):
            self.unpack(self.archive)
        self.assertEqual(self.output.stat().st_ino, before)
        self.assertEqual(sentinel.read_bytes(), b"existing result")
        self.assertEqual(list(self.root.glob(".restored.restore-*")), [])

    def test_preexisting_output_file_is_unchanged(self):
        self.output.write_bytes(b"existing file")
        with self.assertRaisesRegex(ValueError, "output already exists"):
            self.unpack(self.archive)
        self.assertEqual(self.output.read_bytes(), b"existing file")

    def test_concurrent_empty_destination_is_not_replaced(self):
        publish = evidence_archive.publish_directory
        destination_identity = []

        def create_destination_then_publish(staged, output):
            output.mkdir()
            destination_identity.append(output.stat().st_ino)
            publish(staged, output)

        with mock.patch.object(
            evidence_archive,
            "publish_directory",
            side_effect=create_destination_then_publish,
        ):
            with self.assertRaises(FileExistsError):
                self.unpack(self.archive)
        self.assertEqual(self.output.stat().st_ino, destination_identity[0])
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertEqual(list(self.root.glob(".restored.restore-*")), [])

    def test_cli_accepts_complete_local_archive(self):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(Path(evidence_archive.__file__).resolve()),
                "unpack",
                "--index",
                str(self.index),
                "--archive",
                str(self.archive),
                "--output",
                str(self.output),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_restored(json.loads(result.stdout))


if __name__ == "__main__":
    unittest.main()
