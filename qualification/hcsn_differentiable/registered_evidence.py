"""Read only exact historical bytes from the current registered archive store.

An approved active view and its archived original are separate identities.
This adapter never grants scientific acceptance and never executes an archive.
"""

import hashlib
import os
from pathlib import Path
import stat
import types


READER_PATH = "qa/repository-consolidation/20261115/restore_raw_evidence.py"
READER_SHA256 = "55c880606d5a564985fe631e218812868c21e882d77f08bab44eeac6f6be97f6"


def _reader_bytes(root):
    path = root / READER_PATH
    if any(parent.is_symlink() for parent in path.parents):
        raise ValueError("registered reader parent is a symbolic link")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("registered reader is not a regular single-link file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    identity = lambda value: (
        value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns,
        value.st_ctime_ns, value.st_mode, value.st_nlink,
    )
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if identity(os.fstat(stream.fileno())) != identity(before):
            raise ValueError("registered reader changed before reading")
        data = stream.read(64 * 1024 + 1)
        after = os.fstat(stream.fileno())
    if (
        identity(before) != identity(after)
        or identity(before) != identity(path.lstat())
        or hashlib.sha256(data).hexdigest() != READER_SHA256
    ):
        raise ValueError("registered reader changed or has an unapproved identity")
    return data


class RegisteredEvidence:
    """Optional adapter; roots without the reader keep the original raw checks."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.reader = None
        self.index = None
        self.absent = False
        self.records = {}

    def _load(self):
        if self.reader is not None:
            return True
        if self.absent:
            return False
        path = self.root / READER_PATH
        if not path.exists() and not path.is_symlink():
            self.absent = True
            return False
        source = _reader_bytes(self.root)
        reader = types.ModuleType("_hcsn_verified_registered_reader")
        reader.__file__ = str(path)
        # Execute the pinned current reader, never the historical evidence.
        exec(compile(source, str(path), "exec"), reader.__dict__)
        index = reader.entries(self.root)
        self.reader, self.index = reader, index
        return True

    def _capture(self, relative, limit, *, optional=False):
        path = self.root / relative
        if optional and not path.exists() and not path.is_symlink():
            return None
        data = self.reader.read_regular(self.root, relative, limit)
        observed = path.lstat()
        return {
            "path": relative,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "file_identity": list(self.reader.identity(observed)),
        }

    def read(self, relative, expected_bytes, expected_sha256):
        """Return historical bytes and both identities, or None if unregistered."""
        relative = str(relative)
        if not self._load() or relative not in self.index:
            return None
        entry = self.index[relative]
        if expected_bytes is None:
            expected_bytes = entry["original_bytes"]
        if (
            entry["original_bytes"] != expected_bytes
            or entry["original_sha256"] != expected_sha256
        ):
            raise ValueError("registered storage differs from the original declaration")
        display = self.reader.ARCHIVE_NOTICE_SHA256.get(relative)
        limit = max(expected_bytes, 16 * 1024) if display else expected_bytes
        raw = self._capture(relative, limit, optional=True)
        archived = raw is None or (display is not None and raw["sha256"] == display)
        storage_path = entry["stored_path"] if archived else relative
        storage_limit = entry["stored_bytes"] if archived else limit
        stored = self._capture(storage_path, storage_limit)
        original = self.reader.read_verified(
            self.root, relative, expected_bytes, expected_sha256, index=self.index
        )
        if (
            self._capture(relative, limit, optional=True) != raw
            or self._capture(storage_path, storage_limit) != stored
        ):
            raise ValueError("registered evidence changed during verification")
        record = {
            "original": {
                "path": relative,
                "bytes": len(original),
                "sha256": hashlib.sha256(original).hexdigest(),
            },
            "storage": {**stored, "encoding": "gzip" if archived else "raw"},
            "active_view": raw if archived and raw is not None else None,
        }
        if relative in self.records and self.records[relative] != record:
            raise ValueError("registered evidence changed between observations")
        self.records[relative] = record
        return original, record

    def resolve_link(self, relative):
        """Check a registered original before returning its physical storage path."""
        relative = str(relative)
        if not self._load() or relative not in self.index:
            return None
        entry = self.index[relative]
        result = self.read(relative, entry["original_bytes"], entry["original_sha256"])
        return result[1]["storage"]["path"]

    def verify_unchanged(self):
        if self.reader is None:
            return
        _reader_bytes(self.root)
        if self.reader.entries(self.root) != self.index:
            raise ValueError("registered storage inventory changed during verification")
        for relative, record in tuple(self.records.items()):
            self.read(
                relative, record["original"]["bytes"], record["original"]["sha256"]
            )
