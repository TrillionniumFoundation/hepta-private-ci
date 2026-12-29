"""Create-only bounded evidence. OS write failures remain failures, not fabricated data."""
import hashlib
import json
import os
from pathlib import Path
import re
from lp_arithmetic import plain, ResourceFailure


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        self.bytes_written = 0
        self.files = {}
        self.sequence = 0
        self.total_cap = 16*1024*1024
        self.file_cap = 2*1024*1024

    def _reserve(self, length):
        if length > self.file_cap or self.bytes_written+length > self.total_cap:
            raise ResourceFailure("evidence_bytes", "Evidence capacity exhausted before write")

    def write(self, name, data):
        if re.fullmatch(r"[A-Za-z0-9_.-]+", name) is None:
            raise ValueError("Evidence names are bounded local filenames")
        self._reserve(len(data))
        path = self.root/name
        with path.open("xb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        returned = path.read_bytes()
        if returned != data:
            raise OSError("Evidence readback differs from the returned bytes")
        self.bytes_written += len(data)
        self.files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def save(self, name, value):
        data = json.dumps(plain(value), sort_keys=True, ensure_ascii=True, indent=2,
                          allow_nan=False).encode("ascii")+b"\n"
        self.write(name, data)

    def raw(self, name, value):
        """Retain deliberately invalid JSON fixtures without accepting them as exact data."""
        data = json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2,
                          allow_nan=False).encode("ascii")+b"\n"
        self.write(name, data)

    def event(self, value):
        # One durable file per event avoids an unbounded journal append and preserves prefixes.
        self.sequence += 1
        self.save("event_"+str(self.sequence).zfill(5)+".json", value)

    def finish(self):
        self.save("FILE_MANIFEST.json", {"files": dict(self.files),
            "payload_bytes_before_manifest": self.bytes_written, "events": self.sequence})
