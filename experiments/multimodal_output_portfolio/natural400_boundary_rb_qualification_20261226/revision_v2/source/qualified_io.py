"""Bounded create-only records, source admission and ordinary file hashing."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import time

RAW_CAP = 16 * 1024 * 1024
FILE_CAP = 2 * 1024 * 1024
CONTROL_RESERVE = 131072
COOPERATIVE_SECONDS = 50.0


def plain(value):
    if type(value) is Fraction:
        return {"type": "Fraction", "numerator": str(value.numerator),
                "denominator": str(value.denominator)}
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return {"type": "F64", "hex": value.hex()}
    if is_dataclass(value):
        return {field.name: plain(getattr(value, field.name)) for field in fields(value)}
    if type(value) in (tuple, list):
        return [plain(item) for item in value]
    if type(value) is dict and all(type(key) is str for key in value):
        return {key: plain(item) for key, item in value.items()}
    raise TypeError("Explicit finite JSON value required")


def encode(value):
    return (json.dumps(plain(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def write_all(fd, raw, account=None, writer=None):
    writer = os.write if writer is None else writer
    offset = 0
    while offset < len(raw):
        count = writer(fd, raw[offset:])
        if type(count) is not int or count <= 0 or count > len(raw) - offset:
            raise OSError("No valid write progress; actual prefix retained")
        offset += count
        if account is not None:
            account(count)
    return offset


def create_bytes(path, raw, account=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        write_all(fd, raw, account)
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("Saved bytes differ on immediate readback")


def create_json(path, value):
    create_bytes(path, encode(value))


def digest(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def admit_source(source, expected):
    source = Path(source).resolve()
    raw = (source / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Expected complete source manifest differs")
    manifest = json.loads(raw)
    members = manifest["files"]
    actual = {path.name for path in source.iterdir()}
    if actual != set(members) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("Unexpected/missing source members")
    for name, identity in members.items():
        if Path(name).name != name or name in ("", ".", ".."):
            raise ValueError("Source members must be single ordinary filenames")
        if digest(source / name) != identity:
            raise ValueError("Source member differs: " + name)
    return manifest


class _Budget:
    """One shared physical/logical ledger for root and pure-IO fixture stores."""
    def __init__(self):
        self.physical_written = 0
        self.logical_generated = 0


class Store:
    """Immediate complete writes; durable journal prefixes at explicit boundaries."""
    def __init__(self, root, *, budget=None):
        if budget is not None and type(budget) is not _Budget:
            raise ValueError("Internal exact shared budget required")
        self.budget = _Budget() if budget is None else budget
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        self.started = time.monotonic()
        self.cpu_started = time.process_time()
        self.logical_generated = 0
        self.physical_written = 0
        self.completed_files = 0
        self.events = 0
        self.last_attempt = None
        self.last_event_attempt = None
        self.cooperative_checks = 0
        self.last_cooperative_location = None
        self.timing = {name: {"attempts": 0, "wall_ns": 0, "cpu_ns": 0}
                       for name in ("encoding", "write", "fsync", "readback", "hashing")}
        self.journal_written = 0
        self.journal_verified = 0
        self.journal_fsynced = 0
        self.pending = bytearray()
        self.journal_hash = hashlib.sha256()
        self.verified_hash = hashlib.sha256()
        self.boundary_attempts = 0
        self.boundaries_acknowledged = 0
        self.last_boundary = None
        self.full_journal_readback = None
        self.close_errors = []
        self.journal = os.open(self.root / "journal.jsonl",
                               os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)

    def _timed(self, name, function, *args):
        row = self.timing[name]
        row["attempts"] += 1
        wall, cpu = time.monotonic_ns(), time.process_time_ns()
        try:
            return function(*args)
        finally:
            row["wall_ns"] += time.monotonic_ns() - wall
            row["cpu_ns"] += time.process_time_ns() - cpu

    def _account(self, count):
        self.physical_written += count
        self.budget.physical_written += count

    def check_time(self, location="unspecified"):
        self.cooperative_checks += 1
        self.last_cooperative_location = location
        if time.monotonic() - self.started > COOPERATIVE_SECONDS:
            raise TimeoutError("Fixed cooperative work deadline at " + location)

    def _admit(self, raw, name):
        self.logical_generated += len(raw)
        self.budget.logical_generated += len(raw)
        self.last_attempt = {"name": name, "bytes": len(raw),
                             "sha256": self._timed(
                                 "hashing", lambda: hashlib.sha256(raw).hexdigest())}
        if len(raw) > FILE_CAP or self.budget.physical_written + len(raw) > RAW_CAP:
            raise RuntimeError("Fixed original-output byte cap")

    def put(self, name, value):
        if not name.endswith(".json") or ".." in Path(name).parts or Path(name).is_absolute():
            raise ValueError("Relative JSON output member required")
        raw = self._timed("encoding", encode, value)
        self._admit(raw, name)
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            self._timed("write", write_all, fd, raw, self._account)
            self._timed("fsync", os.fsync, fd)
        finally:
            os.close(fd)
        retained = self._timed("readback", path.read_bytes)
        if retained != raw:
            raise OSError("Saved bytes differ on immediate readback")
        self.completed_files += 1

    def event(self, kind, name, **extra):
        if self.journal is None:
            raise OSError("Journal already closed")
        raw = self._timed("encoding", encode,
                         {"index": self.events, "kind": kind, "case": name, **extra})
        self._admit(raw, "journal.jsonl")
        first = self.journal_written
        self.last_event_attempt = {"index": self.events, "kind": kind, "case": name,
                                   "start": first, "expected_bytes": len(raw),
                                   "written_bytes": 0, "complete_write": False}
        copied = 0

        def account(count):
            nonlocal copied
            # This callback runs after os.write reports actual progress.
            chunk = raw[copied:copied + count]
            self._account(count)
            self.journal_written += count
            self.last_event_attempt["written_bytes"] += count
            copied += count
            self.pending.extend(chunk)
            self.journal_hash.update(chunk)

        self._timed("write", write_all, self.journal, raw, account)
        self.events += 1
        self.last_event_attempt["complete_write"] = True
        # No primitive fsync claim: boundary() records durable prefix acknowledgments.

    def _read_pending(self, first, expected):
        got_hash = hashlib.sha256()
        size = 0
        with open(self.root / "journal.jsonl", "rb", buffering=0) as stream:
            if os.fstat(stream.fileno()).st_size != self.journal_written:
                raise OSError("Journal size differs before prefix readback")
            stream.seek(first)
            while size < len(expected):
                raw = stream.read(min(65536, len(expected) - size))
                if not raw or raw != expected[size:size + len(raw)]:
                    raise OSError("Journal pending prefix differs")
                got_hash.update(raw)
                size += len(raw)
            if stream.read(1):
                raise OSError("Unexpected journal suffix at boundary")
        return {"bytes": size, "sha256": got_hash.hexdigest()}

    def boundary(self, name):
        """Verify every byte since the previous prefix, then retain a separate ACK."""
        if self.journal is None:
            raise OSError("Journal already closed")
        ordinal = self.boundary_attempts
        self.boundary_attempts += 1
        first, last = self.journal_verified, self.journal_written
        expected = bytes(self.pending)
        self.last_boundary = {"ordinal": ordinal, "name": name, "start": first, "end": last,
                              "status": "attempted", "complete_events_written": self.events}
        if first + len(expected) != last:
            raise OSError("In-memory pending prefix is incomplete")
        self._timed("fsync", os.fsync, self.journal)
        self.journal_fsynced = last
        retained = self._timed("readback", self._read_pending, first, expected)
        if retained["bytes"] != len(expected):
            raise OSError("Incomplete journal boundary readback")
        self.verified_hash.update(expected)
        if self.verified_hash.hexdigest() != self.journal_hash.hexdigest():
            raise OSError("Cumulative written/read journal identity differs")
        self.journal_verified = last
        self.pending.clear()
        row = {**self.last_boundary, "status": "journal_prefix_fsynced_and_readback_equal",
               "complete_segment_readback": retained,
               "cumulative_sha256": self.verified_hash.hexdigest(),
               "primitive_records_independently_fsynced": False,
               "acknowledgment_file": "durability/%04d_ACK.json" % ordinal}
        self.last_boundary = dict(row)
        self.put(row["acknowledgment_file"], row)
        self.boundaries_acknowledged += 1
        self.last_boundary["acknowledgment_file_retained"] = True
        return row

    def _read_full_journal(self):
        value = hashlib.sha256()
        size, lines = 0, 0
        with open(self.root / "journal.jsonl", "rb", buffering=0) as stream:
            while True:
                raw = stream.read(65536)
                if not raw:
                    break
                value.update(raw)
                size += len(raw)
                lines += raw.count(b"\n")
        expected = {"bytes": self.journal_written, "sha256": self.journal_hash.hexdigest()}
        actual = {"bytes": size, "sha256": value.hexdigest()}
        if actual != expected:
            raise OSError("Final complete journal readback differs")
        return {**actual, "newline_count": lines,
                "complete_events_claimed": self.events,
                "actual_prefix_verified": True,
                "all_events_durable": self.journal_fsynced == size,
                "partial_event_if_any": (None if self.last_event_attempt is None
                    or self.last_event_attempt["complete_write"] else dict(self.last_event_attempt))}

    def close(self):
        if self.journal is None:
            return
        try:
            try:
                self.boundary("FINALIZE")
            except BaseException as error:
                self.close_errors.append({"operation": "final_boundary", "type": type(error).__name__,
                                          "message": str(error)})
            # A boundary/ACK error must not skip the independent complete readback.
            try:
                self.full_journal_readback = self._timed("readback", self._read_full_journal)
            except BaseException as error:
                self.close_errors.append({"operation": "complete_journal_readback",
                                          "type": type(error).__name__, "message": str(error)})
        finally:
            fd, self.journal = self.journal, None
            try:
                os.close(fd)
            except BaseException as error:
                self.close_errors.append({"operation": "close_fd", "type": type(error).__name__,
                                          "message": str(error)})
        if self.close_errors:
            raise OSError("Journal finalization incomplete: " + repr(self.close_errors))

    def counters(self):
        return {"logical_json_bytes_generated": self.logical_generated,
                "physical_bytes_written": self.physical_written,
                "shared_physical_bytes_written": self.budget.physical_written,
                "shared_logical_json_bytes_generated": self.budget.logical_generated,
                "completed_json_files": self.completed_files, "journal_events": self.events,
                "last_attempt": None if self.last_attempt is None else dict(self.last_attempt),
                "last_event_attempt": None if self.last_event_attempt is None else dict(self.last_event_attempt),
                "journal_written_bytes": self.journal_written,
                "journal_fsynced_bytes": self.journal_fsynced,
                "journal_readback_verified_bytes": self.journal_verified,
                "journal_pending_bytes": len(self.pending),
                "boundary_attempts": self.boundary_attempts,
                "durable_prefix_acknowledgments": self.boundaries_acknowledged,
                "last_boundary": None if self.last_boundary is None else dict(self.last_boundary),
                "final_complete_journal_readback": (None if self.full_journal_readback is None
                    else dict(self.full_journal_readback)),
                "finalization_errors": [dict(row) for row in self.close_errors],
                "timing": {name: dict(row) for name, row in self.timing.items()},
                "timing_scope": "Store encode/write/fsync/readback/hash attempts, including ACK files; final control files and outer snapshots/archive excluded.",
                "timings_are_not_full_cpu_attribution": True,
                "write_timing_includes_accounting_buffer_hash_callbacks": True,
                "cooperative_checks": self.cooperative_checks,
                "last_cooperative_location": self.last_cooperative_location,
                "wall_seconds": time.monotonic() - self.started,
                "cpu_seconds": time.process_time() - self.cpu_started,
                "fraction_primitive_operations_counted": False,
                "primitive_records_independently_fsynced": False}


def file_manifest(root):
    root = Path(root)
    return {"files": {str(path.relative_to(root)): digest(path)
                       for path in sorted(root.rglob("*"))
                       if path.is_file() and path != root / "FILE_MANIFEST.json"}}
