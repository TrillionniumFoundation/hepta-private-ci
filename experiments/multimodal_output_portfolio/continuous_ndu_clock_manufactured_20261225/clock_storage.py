"""Create-only retained layer records; this module performs no solver call."""
import hashlib
import json
import os
from pathlib import Path
import struct
import time

RAW_LIMIT = 64 << 20
NODE = struct.Struct("<dddHH")  # output, cubic root, signed residual, updates, f-evals
REFERENCE = struct.Struct("<dd")  # analytic formula value, forcing
COOPERATIVE_SECONDS = 100.


def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}


class Store:
    def __init__(self, root, started):
        self.root = Path(root)
        self.root.mkdir(parents=False, exist_ok=False)
        self.started = started
        self.written = 0
        self.journal = (self.root/"journal.jsonl").open("x", encoding="utf-8")
        self.sequence = 0
        self.pending = None
        self.formula_entered = self.formula_returned = 0
        self.last_layer = None

    def deadline(self):
        if time.monotonic()-self.started > COOPERATIVE_SECONDS:
            raise TimeoutError("Cooperative work deadline; no restart")

    def charge(self, count):
        self.written += count
        if self.written > RAW_LIMIT:
            raise RuntimeError("Raw artifact cap exceeded; preserve current prefix")

    def event(self, phase, **fields):
        if "phase" in fields or "sequence" in fields:
            raise ValueError("Event identity collision")
        raw = json.dumps({"sequence":self.sequence,"phase":phase,**fields},
                         sort_keys=True, allow_nan=False)+"\n"
        self.sequence += 1
        self.journal.write(raw); self.journal.flush(); os.fsync(self.journal.fileno())
        self.charge(len(raw.encode()))

    def write_json(self, name, value):
        raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with (self.root/name).open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        self.charge(len(raw))
        return pin(raw)

    def open_binary(self, name):
        if "/" in name or "\\" in name or not name.endswith(".bin"):
            raise ValueError("Bounded local binary filename required")
        return (self.root/name).open("xb")

    def append(self, stream, raw):
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        self.charge(len(raw))

    def retain_layer(self, stream, case, n, rows):
        raw = b"".join(NODE.pack(*row) for row in rows)
        self.append(stream,raw)
        self.last_layer = {"case":case,"time_index":n,"nodes":len(rows),
                           "bytes":len(raw),"sha256":pin(raw)["sha256"]}
        return self.last_layer

    def close(self):
        self.journal.close()
