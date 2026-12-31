"""Small private migration evidence, including partial writes and final errors."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import time
import torch

CAP = 4 << 20
EVENT_CAP = 256 << 10
FINAL_RESERVE = 128 << 10


class Evidence:
    def __init__(self, root, started):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.started, self.deadline = started, started + 60.
        self.sequence, self.event_bytes = 0, 0
        self.errors, self.files = [], {}
        self.put("MIGRATION_EVENTS.jsonl", b"")

    def guard(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError("fixed migration 60-second deadline")

    def error(self, stage, exc):
        self.errors.append(dict(stage=stage, type=type(exc).__name__,
                                message=str(exc)[:2048]))

    def record_retention_failure(self, scope, error):
        """Compatibility with the unchanged training_meter.Meter protocol."""
        self.error(scope, error)

    def retained(self):
        total = 0
        for path in self.root.iterdir():
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > CAP:
                raise ValueError("bounded single-link migration file")
            total += info.st_size
        return total

    def put(self, name, raw, final=False, append=False):
        if Path(name).name != name or len(raw) > CAP:
            raise ValueError("bounded flat migration path")
        maximum = CAP if final else CAP - FINAL_RESERVE
        if self.retained() + len(raw) > maximum:
            raise RuntimeError("migration retained/final capacity")
        path = self.root / name
        flags = os.O_WRONLY | os.O_NOFOLLOW | (os.O_APPEND if append else os.O_CREAT | os.O_EXCL)
        count = len(self.errors)
        fd = os.open(path, flags, 0o600)
        try:
            pos = 0
            while pos < len(raw):
                n = os.write(fd, raw[pos:])
                if not 0 < n <= len(raw) - pos:
                    raise OSError("migration short write")
                pos += n
            os.fsync(fd)
        finally:
            try:
                os.close(fd)
            except BaseException as exc:
                self.error("close:" + name, exc)
        if len(self.errors) != count:
            raise OSError("migration close failure retained")
        actual = path.read_bytes()
        if (append and not actual.endswith(raw)) or (not append and actual != raw):
            raise OSError("migration complete byte readback")
        result = dict(bytes=len(actual), sha256=hashlib.sha256(actual).hexdigest())
        self.files[name] = result
        return result

    def emit(self, phase, payload, allow_late=False):
        if not allow_late:
            self.guard()
        raw = (json.dumps(dict(index=self.sequence, phase=phase, payload=payload,
            host_seconds=time.monotonic() - self.started),
            sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if len(raw) > 16384 or self.event_bytes + len(raw) > EVENT_CAP or self.sequence >= 128:
            raise RuntimeError("migration event bounds")
        self.put("MIGRATION_EVENTS.jsonl", raw, append=True)
        self.sequence += 1
        self.event_bytes += len(raw)

    def tensors(self, name, value):
        memory = io.BytesIO()
        try:
            torch.save(value, memory)
            raw = memory.getvalue()
        finally:
            try:
                memory.close()
            except BaseException as exc:
                self.error("tensor_buffer_close:" + name, exc)
        return self.put(name, raw)

    def document(self, name, value, final=False):
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if final and len(raw) > FINAL_RESERVE:
            raise RuntimeError("migration final receipt bound")
        return self.put(name, raw, final=final)
