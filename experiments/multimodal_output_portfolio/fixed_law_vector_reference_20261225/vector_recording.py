"""Create-only journals retain the first finite-model attempt and its prefix."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import time


def plain(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    return value


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(plain(value), stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


class Trace:
    def __init__(self, path=None):
        self.path = None if path is None else Path(path)
        self.started = time.perf_counter()
        self.events = 0
        if self.path is not None:
            self.path.open("xb").close()

    def emit(self, phase, **fields):
        row = {"index": self.events, "elapsed_seconds": time.perf_counter()-self.started,
               "phase": phase, **plain(fields)}
        self.events += 1
        if self.path is not None:
            with self.path.open("ab") as stream:
                stream.write((json.dumps(row, sort_keys=True, allow_nan=False)+"\n").encode())
                stream.flush()
                os.fsync(stream.fileno())


def file_manifest(root):
    root = Path(root)
    return {str(p.relative_to(root)): {"bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(root.rglob("*")) if p.is_file()}
