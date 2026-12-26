"""Check raw worktree matching with ordinary local Git fixtures."""

import os
from unittest.mock import patch

from hepta_ci_exec import worktree_blobs_match
from test_hepta_ci_exec import GitExecutionFixture


class WorktreeMatchingTests(GitExecutionFixture):
    def test_raw_source_check_from_nested_directory_still_covers_whole_tree(self):
        nested = self.repo / "nested"
        nested.mkdir()
        (nested / "source").write_text("nested source")
        self.git("add", "nested")
        self.git("commit", "-qm", "nested source")
        self.assertTrue(worktree_blobs_match(repository=nested))
        (self.repo / "input").write_text("evil\n")
        self.assertFalse(worktree_blobs_match(repository=nested))

    def test_raw_symlink_blob_binds_link_text(self):
        link = self.repo / "link"
        link.symlink_to("input")
        self.git("add", "link")
        self.git("commit", "-qm", "source symlink")
        self.source = self.git("rev-parse", "HEAD")
        self.assertEqual(self.execute().returncode, 0)
        self.result.unlink()
        self.marker.unlink()
        link.unlink()
        link.symlink_to("other")
        result = self.execute()
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertFalse(self.marker.exists())

    def test_raw_file_hash_reads_bounded_chunks_and_rejects_shorter_file(self):
        large = self.repo / "large"
        large.write_bytes(b"z" * 200_000)
        self.git("add", "large")
        self.git("commit", "-qm", "streamed source")
        original = os.fdopen
        sizes = []

        class Reader:
            def __init__(self, descriptor, mode):
                self.stream = original(descriptor, mode)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.stream.close()

            def fileno(self):
                return self.stream.fileno()

            def read(self, size):
                sizes.append(size)
                return self.stream.read(size)

        with patch("hepta_ci_exec.os.fdopen", Reader):
            self.assertTrue(worktree_blobs_match(repository=self.repo))
        self.assertGreaterEqual(sizes.count(65536), 3)
        self.assertTrue(all(0 < size <= 65536 for size in sizes))
        large.write_bytes(b"z")
        self.assertFalse(worktree_blobs_match(repository=self.repo))
