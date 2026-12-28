"""Use the real failed 1,111,113-byte trace; no new Cell or native work."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from . import semantic_storage as storage
from .native_renewal import RetentionError, durable_json, exception_record


class SemanticStorageTests(unittest.TestCase):
    def setUp(self):
        source = os.environ.get("HEPTA_HYBRID_FAILED_BUNDLE")
        if not source:
            raise RuntimeError("HEPTA_HYBRID_FAILED_BUNDLE must bind the original failed Linux archive")
        archive = Path(source).read_bytes()
        self.assertEqual(hashlib.sha256(archive).hexdigest(),
            "c495e1ce41cff877d5e0c4e21c4b13f1966a6847e6b04b8b5cb264243c4b9f66")
        with zipfile.ZipFile(io.BytesIO(archive)) as handle:
            meta = json.loads(handle.read("postrun-audit/RECONSTRUCTED_SEMANTIC_META.json"))
            compressed = handle.read("postrun-audit/RECONSTRUCTED_SEMANTIC.json.gz")
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as handle:
            body = handle.read(storage.TOTAL_BYTES+1)
        self.assertEqual(len(body), 1111113)
        self.assertEqual(hashlib.sha256(body).hexdigest(), meta["uncompressed_sha256"])
        self.payload = json.loads(body)
        self.temporary = None
        destination = os.environ.get("HEPTA_HYBRID_SEMANTIC_CASES")
        if destination:
            self.directory = Path(destination)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(original_bundle_sha256=hashlib.sha256(archive).hexdigest(),
            original_logical_sha256=meta["uncompressed_sha256"], original_logical_bytes=len(body),
            original_suite_passed=False, native_FFI_calls=0, new_Cell_or_exponential_evaluations=0)

    def tearDown(self):
        durable_json(self.directory/"CASE.json", self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def publish(self):
        result = storage.write_trace(self.directory, self.payload)
        self.evidence["publication"] = result
        return result

    def test_full_real_trace_roundtrip_with_original_control_limit_unchanged(self):
        old = self.directory/"original_control"
        old.mkdir()
        with self.assertRaisesRegex(RetentionError, "control exceeds one MiB") as caught:
            durable_json(old/"SEMANTIC.json", self.payload)
        self.evidence["expected_old_capacity_refusal"] = exception_record(caught.exception)
        self.assertFalse((old/"SEMANTIC.json").exists())
        result = self.publish()
        recovered, raw = storage.read_trace(self.directory/"SEMANTIC.json")
        self.assertEqual(recovered, self.payload)
        self.assertEqual(result["canonical_logical_bytes"], 1111113)
        self.assertEqual(result["entries"], 644)
        self.assertLessEqual(len(raw), 1024*1024)
        self.assertGreater(result["shard_count"], 1)
        self.assertTrue(all(p.stat().st_size <= 128*1024 for p in self.directory.glob("SEMANTIC.*.json")))
        before = {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in self.directory.glob("SEMANTIC*.json")}
        with self.assertRaisesRegex(RuntimeError, "already has a prefix"):
            storage.write_trace(self.directory, self.payload)
        self.assertEqual(before, {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in self.directory.glob("SEMANTIC*.json")})
        self.evidence["full_logical_values_equal"] = True

    def test_real_shard_truncation_refused(self):
        self.publish()
        path = self.directory/"SEMANTIC.0000.json"
        original = path.read_bytes()
        (self.directory/"SHARD_BEFORE.json").write_bytes(original)
        path.write_bytes(original[:-1])
        with self.assertRaisesRegex(RuntimeError, "semantic frozen file size") as caught:
            storage.read_trace(self.directory/"SEMANTIC.json")
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_oversized_declared_shard_refused_before_data_open(self):
        self.publish()
        path = self.directory/"SEMANTIC.json"
        index = json.loads(path.read_bytes())
        (self.directory/"INDEX_BEFORE.json").write_bytes(path.read_bytes())
        index["shards"][0]["bytes"] = storage.SHARD_BYTES+1
        path.write_bytes(storage.encoded(index))
        opened = []
        real_open = storage.os.open
        def observe_open(file, *args, **kwargs):
            opened.append(str(file))
            return real_open(file, *args, **kwargs)
        with patch.object(storage.os, "open", observe_open):
            with self.assertRaisesRegex(RuntimeError, "frozen cumulative byte bound") as caught:
                storage.read_trace(path)
        self.assertEqual(opened, [str(path)])
        self.evidence.update(expected_refusal=exception_record(caught.exception), actual_opened_paths=opened)

    def test_same_byte_shard_path_replacement_during_read_refused(self):
        self.publish()
        path = self.directory/"SEMANTIC.0000.json"
        inode, data = path.stat().st_ino, path.read_bytes()
        real_fdopen = storage.os.fdopen
        replaced = []
        class ReplacingReader:
            def __init__(self, handle):
                self.handle = handle
            def __enter__(self):
                self.handle.__enter__()
                return self
            def __exit__(self, *args):
                return self.handle.__exit__(*args)
            def fileno(self):
                return self.handle.fileno()
            def read(self, count):
                result = self.handle.read(count)
                replacement = path.with_name("replacement.tmp")
                replacement.write_bytes(data)
                os.replace(replacement, path)
                replaced.append(True)
                return result
        def wrapped(fd, *args, **kwargs):
            handle = real_fdopen(fd, *args, **kwargs)
            return ReplacingReader(handle) if os.fstat(fd).st_ino == inode else handle
        with patch.object(storage.os, "fdopen", wrapped):
            with self.assertRaisesRegex(RuntimeError, "path changed during read") as caught:
                storage.read_trace(self.directory/"SEMANTIC.json")
        self.assertEqual(replaced, [True])
        self.assertEqual(path.read_bytes(), data)
        self.evidence.update(expected_refusal=exception_record(caught.exception),
                             actual_same_byte_replacements=len(replaced))


if __name__ == "__main__":
    unittest.main()
