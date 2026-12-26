"""Exercise cold, corrupt and concurrently populated original archive caches."""

import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import prepare_ndu_original_archives as preparation


class OriginalArchivePreparationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache = Path(self.directory.name) / "cache"
        self.cache.mkdir()
        self.raw = b"immutable original registry archive"
        self.package = {"name": "example", "version": "1.2.3",
                        "archive": {"bytes": len(self.raw),
                                    "sha256": hashlib.sha256(self.raw).hexdigest()}}
        self.destination = self.cache / "example-1.2.3.crate"
        self.report = {"passed": False, "archives": []}

    def test_exact_cached_archive_never_downloads(self):
        self.destination.write_bytes(self.raw)
        with patch.object(preparation.urllib.request, "urlopen") as download:
            preparation.prepare(self.cache, [self.package], self.report)
        download.assert_not_called()
        self.assertTrue(self.report["passed"])
        self.assertFalse(self.report["archives"][0]["downloaded"])
        self.assertEqual(self.destination.read_bytes(), self.raw)

    def test_cold_archive_is_published_only_after_original_identity_matches(self):
        with patch.object(preparation.urllib.request, "urlopen", return_value=io.BytesIO(self.raw)) as download:
            preparation.prepare(self.cache, [self.package], self.report)
        download.assert_called_once_with(
            "https://static.crates.io/crates/example/example-1.2.3.crate", timeout=60)
        self.assertTrue(self.report["passed"])
        self.assertTrue(self.report["archives"][0]["downloaded"])
        self.assertEqual(list(self.cache.iterdir()), [self.destination])
        self.assertEqual(self.destination.read_bytes(), self.raw)

    def test_corrupt_existing_archive_is_preserved_and_rejected(self):
        corrupted = b"x" * len(self.raw)
        self.destination.write_bytes(corrupted)
        with patch.object(preparation.urllib.request, "urlopen") as download:
            with self.assertRaisesRegex(ValueError, "cached original archive bytes differ"):
                preparation.prepare(self.cache, [self.package], self.report)
        download.assert_not_called()
        self.assertFalse(self.report["passed"])
        self.assertEqual(self.destination.read_bytes(), corrupted)

    def test_truncated_oversized_and_substituted_downloads_are_not_published(self):
        for raw in (self.raw[:-1], self.raw + b"x", b"x" * len(self.raw)):
            with self.subTest(raw=raw):
                report = {"passed": False, "archives": []}
                with patch.object(preparation.urllib.request, "urlopen", return_value=io.BytesIO(raw)):
                    with self.assertRaisesRegex(ValueError, "downloaded original archive differs"):
                        preparation.prepare(self.cache, [self.package], report)
                self.assertFalse(report["passed"])
                self.assertEqual(list(self.cache.iterdir()), [])

    def test_concurrent_valid_archive_is_verified_without_replacement(self):
        def arrive(url, timeout):
            self.destination.write_bytes(self.raw)
            return io.BytesIO(self.raw)

        with patch.object(preparation.urllib.request, "urlopen", side_effect=arrive):
            preparation.prepare(self.cache, [self.package], self.report)
        self.assertTrue(self.report["passed"])
        self.assertFalse(self.report["archives"][0]["downloaded"])
        self.assertEqual(self.destination.read_bytes(), self.raw)
        self.assertEqual(list(self.cache.iterdir()), [self.destination])

    def test_concurrent_corrupt_archive_is_preserved_and_rejected(self):
        corrupted = b"x" * len(self.raw)

        def arrive(url, timeout):
            self.destination.write_bytes(corrupted)
            return io.BytesIO(self.raw)

        with patch.object(preparation.urllib.request, "urlopen", side_effect=arrive):
            with self.assertRaisesRegex(ValueError, "cached original archive bytes differ"):
                preparation.prepare(self.cache, [self.package], self.report)
        self.assertFalse(self.report["passed"])
        self.assertEqual(self.destination.read_bytes(), corrupted)
        self.assertEqual(list(self.cache.iterdir()), [self.destination])

    def test_nonregular_archive_is_rejected_before_downloading(self):
        self.destination.mkdir()
        with patch.object(preparation.urllib.request, "urlopen") as download:
            with self.assertRaisesRegex(ValueError, "cached original archive kind or length differs"):
                preparation.prepare(self.cache, [self.package], self.report)
        download.assert_not_called()
        self.assertFalse(self.report["passed"])


if __name__ == "__main__":
    unittest.main()
