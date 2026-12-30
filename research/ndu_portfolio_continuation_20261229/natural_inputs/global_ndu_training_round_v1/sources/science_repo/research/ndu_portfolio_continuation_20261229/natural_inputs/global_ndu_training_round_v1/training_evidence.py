"""Bounded, durable experiment evidence; no optimizer or model execution here."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import torch

ROW_CAP = 16384
SEGMENT_CAP = 2 * 1024 * 1024
PUBLIC_CAP = 32 * 1024 * 1024
PRIVATE_CAP = 64 * 1024 * 1024
FILE_CAP = 4 * 1024 * 1024


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class Evidence:
    def __init__(self, root, started):
        self.root = Path(root).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.private = self.root / "private"
        self.private.mkdir(mode=0o700)
        self.started, self.deadline = started, started + 450.0
        self.sequence, self.segment, self.segment_bytes = 0, 0, 0
        self.public_bytes, self.physical_written_bytes = 0, 0
        self.private_files, self.retention_errors = {}, []
        self.latest = {}
        self.journal = None

    def guard(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError("fixed 450-second scientific activity deadline")

    def emit(self, phase, payload, allow_late=False):
        if not allow_late:
            self.guard()
        row = dict(index=self.sequence, phase=phase,
                   host_elapsed_seconds=time.monotonic() - self.started, payload=payload)
        raw = encoded(row)
        if len(raw) > ROW_CAP or self.sequence >= 10000 or self.public_bytes + len(raw) > PUBLIC_CAP:
            raise RuntimeError("bounded public event evidence exhausted")
        if self.journal is None or self.segment_bytes + len(raw) > SEGMENT_CAP:
            if self.journal is not None:
                self.journal.close()
                self.segment += 1
            if self.segment >= 16:
                raise RuntimeError("bounded journal segments exhausted")
            path = self.root / ("EVENTS.%03d.jsonl" % self.segment)
            self.journal = path.open("xb")
            os.chmod(path, 0o600)
            self.segment_bytes = 0
        if self.journal.write(raw) != len(raw):
            raise OSError("short journal write")
        self.journal.flush()
        os.fsync(self.journal.fileno())
        self.sequence += 1
        self.segment_bytes += len(raw)
        self.public_bytes += len(raw)
        self.physical_written_bytes += len(raw)
        self.latest = dict(index=row["index"], phase=phase)

    def document(self, name, value):
        if Path(name).name != name or not name.endswith(".json"):
            raise ValueError("flat public JSON name")
        raw = encoded(value)
        if len(raw) > FILE_CAP or self.public_bytes + len(raw) > PUBLIC_CAP:
            raise RuntimeError("public document cap")
        path = self.root / name
        with path.open("xb") as stream:
            os.chmod(path, 0o600)
            if stream.write(raw) != len(raw):
                raise OSError("short document write")
            stream.flush()
            os.fsync(stream.fileno())
        self.public_bytes += len(raw)
        self.physical_written_bytes += len(raw)
        return dict(file=name, **identity(raw))

    def tensors(self, name, value, replace=False):
        if Path(name).name != name or not name.endswith(".pt"):
            raise ValueError("flat private Tensor name")
        destination = self.private / name
        if replace and name not in self.private_files:
            raise ValueError("replace only this experiment's known current state")
        if not replace and destination.exists():
            raise ValueError("new private artifact required")
        stream = io.BytesIO()
        torch.save(value, stream)
        view = stream.getbuffer()
        size = view.nbytes
        old_size = self.private_files.get(name, {}).get("bytes", 0)
        retained = sum(row["bytes"] for row in self.private_files.values()) - old_size + size
        if size > FILE_CAP or retained > PRIVATE_CAP or len(self.private_files) + int(not replace) > 32:
            raise RuntimeError("fixed retained private artifact budget")
        temporary = self.private / (name + ".pending")
        digest = hashlib.sha256(view).hexdigest()
        with temporary.open("xb") as target:
            os.chmod(temporary, 0o600)
            if target.write(view) != size:
                raise OSError("short private Tensor write")
            target.flush()
            os.fsync(target.fileno())
        if not replace and destination.exists():
            raise ValueError("private destination changed")
        os.replace(temporary, destination)
        fd = os.open(self.private, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        row = dict(bytes=size, sha256=digest)
        self.private_files[name] = row
        self.physical_written_bytes += size
        del view
        stream.close()
        return dict(file=name, **row)

    def record_retention_failure(self, scope, error):
        row = dict(scope=scope, error_type=type(error).__name__, error=str(error)[:512])
        self.retention_errors.append(row)
        try:
            print(json.dumps(dict(evidence_retention_error=row), sort_keys=True), file=sys.stderr)
        except BaseException:
            pass

    def finish(self):
        if self.journal is not None:
            self.journal.flush()
            os.fsync(self.journal.fileno())
            self.journal.close()
            self.journal = None
        return dict(event_rows=self.sequence, event_segments=self.segment + int(self.sequence > 0),
                    public_bytes=self.public_bytes,
                    retained_private_bytes=sum(row["bytes"] for row in self.private_files.values()),
                    physical_evidence_bytes_written=self.physical_written_bytes,
                    private_files=self.private_files, retention_errors=self.retention_errors,
                    all_private_values_remain_private=True)
