"""Create-only retention for the isolated candidate. No source import on write."""
from hashlib import sha256
import json
import os
from pathlib import Path
import time

def raw_write(path, data):
    path = Path(path)
    if type(data) is not bytes:
        raise TypeError("immutable bytes required")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        view = memoryview(data)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("nonpositive write")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != data:
        raise OSError("write readback differs")
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}

def json_write(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf-8")
    return raw_write(path, data)

def failure(exc):
    value = {"type": type(exc).__name__, "message": str(exc)}
    for key in ("counterexample", "validation"):
        if hasattr(exc, key):
            value[key] = getattr(exc, key)
    return value

class Store:
    def __init__(self, root, seconds):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        self.started = time.monotonic()
        self.deadline = self.started + seconds
        self.index = 0
        self.counts = {}

    def event(self, event, **fields):
        name = "journal/%06d.json" % self.index
        self.index += 1
        json_write(self.root / name, {"event": event,
            "elapsed_seconds": time.monotonic() - self.started, **fields})

    def reserve(self, name, bytes_limit=100 << 20):
        # Five queries, each capped upstream at 16 MiB, plus fixed metadata.
        self.event("before_call", call=name, reserve_bytes=bytes_limit)
        if time.monotonic() >= self.deadline:
            raise TimeoutError("cooperative deadline before new operation")
        used = sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
        if used + bytes_limit > 900 << 20:
            raise ValueError("retention admission cap before operation")
        self.counts[name] = self.counts.get(name, 0) + 1

    def call(self, name, operation, retain):
        self.reserve(name)
        try:
            returned = operation()
        except BaseException as exc:
            self.event("call_failed", call=name, failure=failure(exc))
            raise
        # Capture the returned value before quota/deadline/assertion checks.
        try:
            retained = retain(returned)
        except BaseException as exc:
            self.event("returned_capture_failed", call=name, failure=failure(exc),
                       completed_computation=True, complete_return_retained=False)
            raise
        self.event("call_returned", call=name, retained=retained)
        return returned

def manifest(root, errors):
    root = Path(root)
    rows = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("archive source contains symlink")
        if path.is_file() and path.name != "FILE_MANIFEST.json":
            data = path.read_bytes()
            rows[str(path.relative_to(root))] = {
                "bytes": len(data), "sha256": sha256(data).hexdigest()}
    return {"files": rows, "finalization_errors": list(errors)}
