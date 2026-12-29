"""Bounded control stream with frozen-count/byte readback after confirmed joins."""
import os
from pathlib import Path
from threading import Lock
import time

from .io_bound import MAX_BINARY, read_bounded
from .records import decoded, digest, encoded, require

MAX_RECORDS = 8192
MAX_LINE = 65536


class ControlJournal:
    def __init__(self, path):
        self.path = Path(path)
        self._file = self.path.open("xb")
        self._lock, self._records, self._bytes, self._closed = Lock(), 0, 0, False

    def event(self, event, data):
        with self._lock:
            require(not self._closed, "query_control_journal_closed")
            raw = encoded(dict(sequence=self._records, event=event,
                monotonic_ns=time.monotonic_ns(), data=data))+b"\n"
            require(len(raw) <= MAX_LINE and self._records < MAX_RECORDS
                    and self._bytes+len(raw) <= MAX_BINARY, "query_control_journal_budget")
            require(self._file.write(raw) == len(raw), "query_control_short_write")
            self._file.flush()
            os.fsync(self._file.fileno())
            self._records += 1
            self._bytes += len(raw)

    def seal(self):
        # Caller must first confirm that every writer thread has joined.
        with self._lock:
            require(not self._closed, "query_control_journal_already_closed")
            errors = []
            for phase, operation in (("flush", self._file.flush),
                    ("fsync", lambda: os.fsync(self._file.fileno())),
                    ("close", self._file.close)):
                try:
                    operation()
                except BaseException as error:
                    errors.append(dict(phase=phase, type=type(error).__name__,
                                       error=str(error)[:1024]))
            self._closed = True
            require(not errors, "query_control_journal_close_failed:"+repr(errors))
            frozen_records, frozen_bytes = self._records, self._bytes
        raw = read_bounded(self.path, MAX_BINARY)
        require(len(raw) == frozen_bytes, "query_control_frozen_byte_count")
        count, total = 0, 0
        for line in raw.splitlines(keepends=True):
            require(count+1 <= frozen_records and total+len(line) <= frozen_bytes
                    and len(line) <= MAX_LINE and line.endswith(b"\n"),
                    "query_control_readback_growth_or_line")
            value = decoded(line, MAX_LINE)
            require(value["sequence"] == count and encoded(value)+b"\n" == line,
                    "query_control_noncanonical_record")
            count, total = count+1, total+len(line)
        require((count, total) == (frozen_records, frozen_bytes),
                "query_control_truncated_prefix")
        return dict(path=str(self.path), records=count, bytes=total,
                    sha256=digest(raw), frozen_readback=True)
