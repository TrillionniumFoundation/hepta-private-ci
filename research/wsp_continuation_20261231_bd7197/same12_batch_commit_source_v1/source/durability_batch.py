"""Byte-only journal batching. No solver, rational arithmetic, or task inputs.
Complete visible records are reread before use. Commit markers separately bind
the prefix whose data fsync operations and directory sync have returned.
"""
import hashlib
import os
import stat
import time

STAT_KEYS = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
             "st_mode", "st_nlink")

def identity(value):
    return tuple(getattr(value, key) for key in STAT_KEYS)

def checked_segment(C, path, offset, size, file_identity, total_size):
    """Read the actual completed segment; never substitute a memory token."""
    path = C.safe_path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        C.need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
               and (before.st_dev, before.st_ino) == file_identity
               and before.st_size == total_size
               and 0 <= offset <= total_size and 0 <= size <= total_size-offset
               and total_size <= C.RESOURCE["science_file_bytes"],
               "BATCH_VISIBLE_SEGMENT_BOUNDS")
        blocks, count = [], 0
        while count < size:
            block = os.pread(fd, min(65536, size-count), offset+count)
            C.need(bool(block), "BATCH_VISIBLE_READ_PROGRESS")
            blocks.append(block)
            count += len(block)
        C.need(identity(before) == identity(os.fstat(fd)) == identity(path.lstat()),
               "BATCH_VISIBLE_SEGMENT_STABLE")
        return b"".join(blocks)
    finally:
        os.close(fd)

def sync_closed_file(C, root, name, expected, closed_identity, observer, kind):
    """Fsync an exact immutable file, then independently reread its full bytes."""
    C.relative(name)
    C.need("/" not in name, "BATCH_FLAT_MEMBER")
    path = C.safe_path(root/name)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        C.need(identity(before) == closed_identity and stat.S_ISREG(before.st_mode)
               and before.st_nlink == 1 and before.st_size == expected["bytes"],
               "BATCH_CLOSED_FILE_IDENTITY")
        C.observed_io(observer, kind, os.fsync, fd)
        raw = C.observed_io(observer, "batch_commit_readback", C.read, path,
                           expected, C.RESOURCE["science_file_bytes"])
        C.need(identity(before) == identity(os.fstat(fd)) == identity(path.lstat())
               and C.digest(raw) == expected, "BATCH_SYNCED_FULL_READBACK")
        return expected
    finally:
        os.close(fd)

class JournalBatch:
    """Same precharged limits and named-file writer as control.Evidence.
    Only journal fsync is deferred. Named files still use eager exact fsync,
    directory fsync, and full readback. A named envelope may reference staged
    tokens, so a named-file return alone is not a complete durable transaction.
    """
    FORWARDED = frozenset((
        "root", "written", "bytes", "files", "ordinal", "_reserve", "_charge",
    ))

    def __init__(self, control, root, encoder, observer):
        self.C = control
        self.inner = control.Evidence(root, encoder, observer)
        self.pending_journals = {}
        self.journal_hash = None
        self.journal_identity = None
        self.record_readbacks = 0
        self.journal_sync_returns = 0

    def __getattr__(self, name):
        if name in self.FORWARDED:
            return getattr(self.inner, name)
        raise AttributeError(name)

    def save_bytes(self, name, raw):
        return self.inner.save_bytes(name, raw)

    def _close_journal(self):
        C, b = self.C, self.inner
        if b.fd is None:
            return
        fd, b.fd = b.fd, None
        try:
            before = os.fstat(fd)
            C.need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                   and before.st_size == b.journal_bytes
                   and (before.st_dev, before.st_ino) == self.journal_identity,
                   "BATCH_JOURNAL_CLOSE_IDENTITY")
        finally:
            os.close(fd)
        name = "JOURNAL_%03d.private.jsonl" % b.chunk
        expected = {"bytes": b.journal_bytes, "sha256": self.journal_hash.hexdigest()}
        C.observed_io(b.observer, "journal_readback", C.read, b.root/name,
                      expected, C.RESOURCE["science_file_bytes"])
        bound = (b.root/name).lstat()
        C.need(identity(bound) == identity(before), "BATCH_JOURNAL_CLOSED_STABLE")
        b.written[name] = expected
        self.pending_journals[name] = (expected, identity(bound))

    def emit(self, kind, payload):
        C, b = self.C, self.inner
        if b.ordinal >= C.RESOURCE["journal_records"]:
            raise C.EvidenceLimit("JOURNAL_RECORD_LIMIT")
        C.need(type(kind) is str and type(payload) is dict, "JOURNAL_EVENT_SCHEMA")
        raw = b.encoder({"ordinal": b.ordinal+1, "kind": kind,
                         "at_monotonic_ns": time.monotonic_ns(), "payload": payload})
        C.need(len(raw) <= C.RESOURCE["science_file_bytes"], "ONE_JOURNAL_RECORD_SIZE")
        new_chunk = b.fd is None or b.journal_bytes+len(raw) > C.RESOURCE["science_file_bytes"]
        b._reserve(len(raw), new_chunk)
        if new_chunk:
            self._close_journal()
        b._charge(len(raw), new_chunk)
        if new_chunk:
            b.chunk += 1
            b.journal_bytes = 0
            name = "JOURNAL_%03d.private.jsonl" % b.chunk
            b.fd = os.open(b.root/name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            bound = os.fstat(b.fd)
            C.need(stat.S_ISREG(bound.st_mode) and bound.st_nlink == 1
                   and bound.st_size == 0, "BATCH_JOURNAL_CREATE_IDENTITY")
            self.journal_identity = (bound.st_dev, bound.st_ino)
            self.journal_hash = hashlib.sha256()
        name = "JOURNAL_%03d.private.jsonl" % b.chunk
        offset, view = b.journal_bytes, memoryview(raw)
        while view:
            count = C.observed_io(b.observer, "journal_write", os.write, b.fd, view)
            C.need(count > 0, "JOURNAL_WRITE_PROGRESS")
            view = view[count:]
        reread = C.observed_io(b.observer, "journal_record_readback", checked_segment,
                              C, b.root/name, offset, len(raw),
                              self.journal_identity, offset+len(raw))
        C.need(reread == raw, "BATCH_JOURNAL_RECORD_EXACT_BYTES")
        self.journal_hash.update(raw)
        b.ordinal += 1
        b.journal_bytes += len(raw)
        self.record_readbacks += 1

    def sync_pending(self):
        C, b = self.C, self.inner
        C.need(b.fd is None, "BATCH_JOURNAL_CLOSED_BEFORE_COMMIT")
        for name, (expected, closed_identity) in self.pending_journals.items():
            sync_closed_file(C, b.root, name, expected, closed_identity,
                             b.observer, "journal_close_fsync")
            self.journal_sync_returns += 1

    def acknowledge_commit(self):
        self.C.need(self.inner.fd is None, "BATCH_NO_ACTIVE_JOURNAL_AT_COMMIT")
        self.pending_journals.clear()

    def abort_close(self):
        """Close handles only. Never retries a write/fsync or promotes a prefix."""
        if self.inner.fd is not None:
            fd, self.inner.fd = self.inner.fd, None
            os.close(fd)

    def close(self):
        b = self.inner
        self.C.need(b.fd is None and not self.pending_journals,
                    "BATCH_FINAL_JOURNAL_COMMIT_REQUIRED")
        return {"files": b.files, "bytes": b.bytes, "journal_records": b.ordinal,
                "members": dict(b.written),
                "byte_file_counts": "PRECHARGED_ATTEMPT_BOUNDS; EXACT_ON_ALL_SUCCESS",
                "physical_tail_authority": "FINAL_BOUNDED_TREE_INVENTORY",
                "journal_record_exact_readbacks": self.record_readbacks,
                "journal_file_fsync_returns": self.journal_sync_returns}
