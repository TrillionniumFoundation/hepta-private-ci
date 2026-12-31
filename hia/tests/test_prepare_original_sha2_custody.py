"""Failure controls for exact custody restoration and selector publication."""

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare_original_sha2_custody as preparation


class PreparationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-original-sha2-preparation-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.environment = self.root / "github-env"
        self.environment.write_text("EXISTING=value\n")

    def invoke(self, archive, output):
        arguments = ["--repo", str(self.repo), "--archive", str(archive),
                     "--output", str(output), "--rustc", str(self.root / "unused-rustc"),
                     "--github-env", str(self.environment)]
        with contextlib.redirect_stdout(io.StringIO()):
            result = preparation.main(arguments)
        self.assertEqual(result, 1)
        self.assertEqual(self.environment.read_text(), "EXISTING=value\n")

    def test_missing_or_changed_archive_never_publishes_environment(self):
        archive = self.root / "archive.tar.gz"
        output = self.root / "output"
        self.invoke(archive, output)
        self.assertFalse(output.exists())
        for raw in (b"short", b"x" * preparation.ARCHIVE_BYTES):
            archive.write_bytes(raw)
            self.invoke(archive, output)
            self.assertFalse(output.exists())

    def test_archive_symlink_is_rejected_without_touching_its_target(self):
        target = self.root / "original"
        target.write_bytes(b"preserved")
        archive = self.root / "archive.tar.gz"
        archive.symlink_to(target)
        output = self.root / "output"
        self.invoke(archive, output)
        self.assertTrue(archive.is_symlink())
        self.assertEqual(target.read_bytes(), b"preserved")
        self.assertFalse(output.exists())

    def test_existing_output_is_preserved(self):
        output = self.root / "output"
        output.mkdir()
        sentinel = output / "previous-evidence"
        sentinel.write_bytes(b"preserved")
        self.invoke(self.root / "unread-archive", output)
        self.assertEqual(sentinel.read_bytes(), b"preserved")
        self.assertEqual([path.name for path in output.iterdir()], [sentinel.name])

    def test_output_inside_source_is_rejected(self):
        output = self.repo / "unwanted-output"
        self.invoke(self.root / "unread-archive", output)
        self.assertFalse(output.exists())

    def test_output_parent_alias_cannot_create_directories_inside_source(self):
        alias = self.root / "alias"
        alias.symlink_to(self.repo, target_is_directory=True)
        self.invoke(self.root / "unread-archive", alias / "new-parent/output")
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_altered_archive_cannot_be_extracted_directly(self):
        output = self.root / "unwanted-output"
        with self.assertRaisesRegex(ValueError, "archive bytes differ"):
            preparation.restore_archive(b"x" * preparation.ARCHIVE_BYTES, output)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
