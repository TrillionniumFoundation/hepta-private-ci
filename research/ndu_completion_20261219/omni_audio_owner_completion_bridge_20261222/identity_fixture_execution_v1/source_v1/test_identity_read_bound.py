"""Real-file checks of identity's returned-byte bound; no model or fabricated file data."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import os
import tempfile
import unittest
import full_common


class ObservedReader:
    def __init__(self, stream, observed):
        self.stream, self.observed = stream, observed

    def __enter__(self):
        self.stream.__enter__()
        return self

    def __exit__(self, kind, value, traceback):
        return self.stream.__exit__(kind, value, traceback)

    def read(self, amount):
        self.observed["requested"].append(amount)
        raw = self.stream.read(amount)
        self.observed["returned"] += len(raw)
        return raw


@contextmanager
def observe_real_read(path, grow_on_open=False):
    original = Path.open
    observed = {"requested": [], "returned": 0, "growth_applied": False}

    def opened(current, mode="r", *args, **kwargs):
        if current == path and mode == "rb":
            # This is after identity's before stat, before its first payload read.
            if grow_on_open:
                with original(path, "ab", buffering=0) as writer:
                    if writer.write(b"!") != 1:
                        raise OSError("fixture append incomplete")
                    os.fsync(writer.fileno())
                observed["growth_applied"] = True
            return ObservedReader(original(current, mode, *args, **kwargs), observed)
        return original(current, mode, *args, **kwargs)

    Path.open = opened
    try:
        yield observed
    finally:
        Path.open = original


class IdentityReadBoundCases(unittest.TestCase):
    def test_identity_unchanged_file_at_cap(self):
        with tempfile.TemporaryDirectory(prefix="identity-cap-") as directory:
            path = Path(directory) / "member.bin"
            path.write_bytes(b"A" * 64)
            with observe_real_read(path) as observed:
                result = full_common.identity(path, 64)
            self.assertEqual(result, {"bytes": 64, "sha256": sha256(b"A" * 64).hexdigest()})
            self.assertEqual(observed["returned"], 64)
            self.assertLessEqual(max(observed["requested"], default=0), 64)
            self.assertFalse(observed["growth_applied"])

    def test_identity_growth_after_stat_never_returns_over_cap(self):
        with tempfile.TemporaryDirectory(prefix="identity-growth-") as directory:
            path = Path(directory) / "member.bin"
            path.write_bytes(b"A" * 64)
            with observe_real_read(path, grow_on_open=True) as observed:
                with self.assertRaisesRegex(ValueError, "^file_changed_during_identity$"):
                    full_common.identity(path, 64)
            self.assertTrue(observed["growth_applied"])
            self.assertEqual(path.read_bytes(), b"A" * 64 + b"!")
            self.assertEqual(observed["returned"], 64)
            self.assertLessEqual(max(observed["requested"], default=0), 64)

    def test_identity_empty_file_zero_cap(self):
        with tempfile.TemporaryDirectory(prefix="identity-empty-") as directory:
            path = Path(directory) / "member.bin"
            path.write_bytes(b"")
            with observe_real_read(path) as observed:
                result = full_common.identity(path, 0)
            self.assertEqual(result, {"bytes": 0, "sha256": sha256(b"").hexdigest()})
            self.assertEqual(observed["returned"], 0)
            self.assertLessEqual(max(observed["requested"], default=0), 0)

    def test_identity_oversize_rejects_before_payload_open(self):
        with tempfile.TemporaryDirectory(prefix="identity-large-") as directory:
            path = Path(directory) / "member.bin"
            path.write_bytes(b"A" * 65)
            with observe_real_read(path) as observed:
                with self.assertRaisesRegex(ValueError, "^bounded_file_identity$"):
                    full_common.identity(path, 64)
            self.assertEqual(observed["requested"], [])
            self.assertEqual(observed["returned"], 0)
