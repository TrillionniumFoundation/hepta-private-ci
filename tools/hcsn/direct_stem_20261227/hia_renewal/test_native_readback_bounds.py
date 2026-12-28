"""Real-file readback regressions; all callbacks are explicit reference fixtures."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import native_renewal as native


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


@unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "descriptor journal requires O_NOFOLLOW")
class NativeReadbackTests(unittest.TestCase):
    def setUp(self):
        destination = os.environ.get("HEPTA_NATIVE_READBACK_EVIDENCE")
        self.temporary = None
        if destination:
            self.directory = Path(destination)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.prefix = native.NativeReturnPrefix(self.directory)
        self.assertEqual(self.prefix.call("reference_fixture", lambda value: value+1, (6,),
                                         {"scope": "reference_fixture_no_native_ELF"}), 7)
        self.read_count = 0
        self.observed = None

    def tearDown(self):
        before_release = self.prefix.snapshot()
        open_before_release = self.prefix.fd is not None
        self.prefix.release()
        files = {}
        for path in sorted(self.directory.iterdir()):
            if path.is_file():
                raw, stat = path.read_bytes(), path.stat()
                files[path.name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                    device=stat.st_dev, inode=stat.st_ino, links=stat.st_nlink)
        result = dict(test=self._testMethodName, reference_callbacks_only=True, native_ELF_calls=0,
            runtime_source_sha256=hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest(),
            read_calls=self.read_count, observed=self.observed,
            snapshot_before_release=before_release, fd_open_before_release=open_before_release, files=files)
        with (self.directory/"CASE.json").open("xb") as handle:
            handle.write(canonical(result))
            handle.flush()
            os.fsync(handle.fileno())
        print("NATIVE_READBACK_CASE", json.dumps(dict(test=self._testMethodName,
            read_calls=self.read_count, poisoned=before_release["poisoned"],
            closed=before_release["closed"], native_ELF_calls=0), sort_keys=True))
        if self.temporary is not None:
            self.temporary.cleanup()

    def finish(self, outcome="scientific_checks_completed"):
        try:
            result = self.prefix.finish(outcome)
        except BaseException as error:
            self.observed = dict(kind="raised", exception=native.exception_record(error))
            raise
        self.observed = dict(kind="returned", result=result)
        return result

    def replace_path_with_identical_bytes(self):
        path = self.prefix.path
        saved = path.with_name("RENAMED_ORIGINAL.jsonl")
        os.replace(path, saved)
        with path.open("xb") as handle:
            handle.write(saved.read_bytes())
            handle.flush()
            os.fsync(handle.fileno())

    def reader(self, mode):
        owner = self
        original_fdopen = native.os.fdopen

        class ControlledReader:
            def __init__(self, handle):
                self.handle = handle
                lines = owner.prefix.path.read_bytes().splitlines(keepends=True)
                self.sequence = len(lines)
                self.previous = hashlib.sha256(lines[-1]).hexdigest()
                self.call_sequence = owner.prefix.requests+1
                self.pending = False
                self.frozen_records = owner.prefix.durable_records
                self.frozen_bytes = owner.prefix.durable_bytes

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return self.handle.__exit__(*args)

            def fileno(self):
                return self.handle.fileno()

            def readline(self, limit):
                owner.read_count += 1
                if owner.read_count > self.frozen_records+4:
                    raise AssertionError("controlled growth exhausted the finite harness without a readback bound")
                if mode == "growth":
                    if not self.pending:
                        kind = "request"
                        data = dict(call_sequence=self.call_sequence, function="reference_growth",
                                    arguments=[], location={"scope": "reference_fixture_no_native_ELF"})
                    else:
                        kind = "returned"
                        data = dict(call_sequence=self.call_sequence, raw_return=7, raw_type="int")
                        self.call_sequence += 1
                    line = canonical(dict(sequence=self.sequence, previous_sha256=self.previous,
                                          kind=kind, data=data))
                    with owner.prefix.path.open("ab") as handle:
                        handle.write(line)
                        handle.flush()
                        os.fsync(handle.fileno())
                    self.sequence += 1
                    self.previous = hashlib.sha256(line).hexdigest()
                    self.pending = not self.pending
                elif owner.read_count == 1:
                    if mode == "oversized":
                        with owner.prefix.path.open("wb") as handle:
                            handle.write(b"x"*(self.frozen_bytes+1)+b"\n")
                            handle.flush()
                            os.fsync(handle.fileno())
                    elif mode == "truncate":
                        os.truncate(owner.prefix.path, 0)
                    elif mode == "replace":
                        owner.replace_path_with_identical_bytes()
                return self.handle.readline(limit)

        return patch.object(native.os, "fdopen",
                            side_effect=lambda fd, mode: ControlledReader(original_fdopen(fd, mode)))

    def test_normal_quiescent_prefix_finishes(self):
        result = self.finish()
        self.assertTrue(result["closed"])
        self.assertFalse(result["poisoned"])
        self.assertEqual((result["requests"], result["returns_observed"], result["exceptions_observed"]),
                         (1, 1, 0))
        self.assertEqual(result["durable_prefix_sha256"],
                         hashlib.sha256(self.prefix.path.read_bytes()).hexdigest())

    def test_same_inode_growth_stops_at_frozen_record_count(self):
        before = self.prefix.durable_records
        with self.reader("growth"):
            with self.assertRaisesRegex(native.RetentionError, "readback exceeded frozen bounds"):
                self.finish()
        self.assertEqual(self.read_count, before+2)
        self.assertTrue(self.prefix.poisoned)
        self.assertFalse(self.prefix.closed)

    def test_same_inode_oversized_read_stops_before_json_decode(self):
        with self.reader("oversized"):
            with self.assertRaisesRegex(native.RetentionError, "readback exceeded frozen bounds"):
                self.finish()
        self.assertEqual(self.read_count, 1)
        self.assertTrue(self.prefix.poisoned)

    def test_same_inode_truncation_during_readback_refuses(self):
        with self.reader("truncate"):
            with self.assertRaises(native.RetentionError):
                self.finish()
        self.assertEqual(self.prefix.path.stat().st_size, 0)
        self.assertTrue(self.prefix.poisoned)

    def test_path_replacement_during_readback_refuses_identical_bytes(self):
        with self.reader("replace"):
            with self.assertRaisesRegex(native.RetentionError, "journal path changed"):
                self.finish()
        saved = self.prefix.path.with_name("RENAMED_ORIGINAL.jsonl")
        self.assertEqual(self.prefix.path.read_bytes(), saved.read_bytes())
        self.assertNotEqual(self.prefix.path.stat().st_ino, saved.stat().st_ino)
        self.assertTrue(self.prefix.poisoned)

    def test_path_replacement_before_open_refuses_identical_bytes(self):
        original_open = native.os.open
        replaced = []

        def open_replacement(path, flags, *args, **kwargs):
            if Path(path) == self.prefix.path and not flags & (os.O_WRONLY | os.O_RDWR) and not replaced:
                self.replace_path_with_identical_bytes()
                replaced.append(True)
            return original_open(path, flags, *args, **kwargs)

        with patch.object(native.os, "open", side_effect=open_replacement):
            with self.assertRaisesRegex(native.RetentionError, "readback identity differs"):
                self.finish()
        self.assertEqual(replaced, [True])
        self.assertTrue(self.prefix.poisoned)

    def test_recorded_exception_can_finish_as_failed(self):
        def fail():
            raise ValueError("retained reference callback exception")

        with self.assertRaisesRegex(ValueError, "reference callback exception"):
            self.prefix.call("reference_exception", fail, (), {"scope": "reference_fixture_no_native_ELF"})
        result = self.finish("failed")
        self.assertEqual((result["requests"], result["returns_observed"], result["exceptions_observed"]),
                         (2, 1, 1))
        self.assertTrue(result["closed"])
        self.assertFalse(result["poisoned"])


if __name__ == "__main__":
    unittest.main()
