"""Create-only, fsync-ordered native-call evidence. No resumptions or retries."""

import hashlib
import json
import os
from pathlib import Path


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class DurableJournal:
    def __init__(self, path, identity, max_calls, max_bytes=64 * 1024 * 1024):
        require(type(max_calls) is int and 0 < max_calls <= 16384, "invalid call budget")
        require(type(max_bytes) is int and 4096 <= max_bytes <= 64 * 1024 * 1024,
                "invalid evidence budget")
        self.path = Path(path)
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self.max_calls, self.max_bytes = max_calls, max_bytes
        self.attempts, self.completed, self.written = 0, 0, 0
        self.pending = None
        self.poisoned, self.sealed = False, False
        self._append({"event": "header", "schema": "hepta.hcsn.hia-joint-journal.v1",
                      "identity": identity, "max_calls": max_calls, "max_bytes": max_bytes})
        directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    def _append(self, item):
        require(not self.poisoned and not self.sealed, "journal is not writable")
        data = (json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n").encode()
        try:
            require(self.written + len(data) <= self.max_bytes, "journal evidence budget exceeded")
            remaining = memoryview(data)
            while remaining:
                count = os.write(self.fd, remaining)
                require(count > 0, "short journal write")
                remaining = remaining[count:]
            os.fsync(self.fd)
            self.written += len(data)
        except BaseException:
            self.poisoned = True
            raise

    def begin(self, request):
        require(self.pending is None, "previous native request is incomplete")
        require(self.attempts < self.max_calls, "native call budget exhausted")
        index = self.attempts
        self._append({**request, "event": "request", "index": index})
        self.pending = index
        self.attempts += 1
        return index

    def finish(self, index, outcome):
        require(self.pending == index, "native outcome does not match its request")
        self._append({**outcome, "event": "outcome", "index": index})
        self.completed += 1
        self.pending = None

    def seal(self, status, summary):
        require(self.pending is None, "cannot seal an incomplete native call")
        require(status in ("complete", "failed"), "invalid journal status")
        self._append({"event": "terminal", "status": status,
                      "attempts": self.attempts, "completed": self.completed, "summary": summary})
        self.sealed = True
        os.close(self.fd)
        self.fd = None
        raw = self.path.read_bytes()
        require(len(raw) == self.written, "retained journal size differs")
        return {"path": self.path.name, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(), "status": status}

    def close_incomplete(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        self.poisoned = True
