"""Create-only retained invocation/return journal; no numerical dependencies."""
import json
import os
from pathlib import Path
from checked_io import write_all, write_json

class Recorder:
    def __init__(self, root, cap=8 << 20):
        self.root = Path(root)
        self.path = self.root / "journal.jsonl"
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self.cap, self.complete_bytes, self.records = cap, 0, 0
        self._last_event_bytes = None
        self.calls = {"intents": 0, "returns": 0, "failures": 0}
        self.closed = False

    @property
    def last_event(self):
        """Return a detached copy of the last completed write-and-fsync snapshot."""
        if self._last_event_bytes is None:
            return None
        return json.loads(self._last_event_bytes)

    def event(self, kind, value):
        event = {"index": self.records, "kind": kind, "value": value}
        raw = (json.dumps(event, sort_keys=True, allow_nan=False) + "\n").encode()
        if len(raw) > 2 << 20 or self.complete_bytes + len(raw) > self.cap:
            raise ValueError("fixed retained journal byte budget")
        write_all(self.fd, raw)
        os.fsync(self.fd)
        self._last_event_bytes = raw
        self.complete_bytes += len(raw)
        self.records += 1

    def invoke(self, name, argument, callback, counts):
        self.calls["intents"] += 1
        self.event("call_intent", {"name": name, "argument": argument, "engine_counts": dict(counts)})
        try:
            result = callback()
        except BaseException as error:
            self.calls["failures"] += 1
            self.event("call_error", {"name": name, "type": type(error).__name__,
                "message": str(error), "engine_counts": dict(counts)})
            raise
        self.calls["returns"] += 1
        self.event("call_return", {"name": name, "value": result.record(),
            "engine_counts": dict(counts)})
        return result

    def close(self):
        if not self.closed:
            os.fsync(self.fd)
            os.close(self.fd)
            self.closed = True
        actual = self.path.read_bytes()
        write_json(self.root / "JOURNAL_CLOSE.json", {"records_complete": self.records,
            "complete_bytes": self.complete_bytes, "actual_bytes": len(actual),
            "exact_complete_prefix": len(actual) == self.complete_bytes,
            "calls": dict(self.calls)})
        if len(actual) != self.complete_bytes:
            raise OSError("journal contains an incomplete retained suffix")
