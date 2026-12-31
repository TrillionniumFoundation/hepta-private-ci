"""Bounded relative-file I/O for a portable, source-frozen HCSN bundle."""
from pathlib import Path, PurePosixPath
from fractions import Fraction as F
import hashlib
import json
import os
import re
import time

FILE_CAP = 8388608

def need(ok, text):
    if not ok:
        raise ValueError(text)

def encode(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if type(value) in (list, tuple):
        return [encode(x) for x in value]
    if type(value) is dict:
        return {k: encode(x) for k, x in value.items()}
    return value

def canonical(value):
    return json.dumps(encode(value), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def parse_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
        parse_constant=lambda text: (_ for _ in ()).throw(ValueError("nonfinite JSON constant")))

def relative(name):
    need(type(name) is str and 1 <= len(name) <= 256 and "\\" not in name, "relative path string")
    path = PurePosixPath(name)
    need(not path.is_absolute() and str(path) == name and
         all(part not in ("", ".", "..") for part in path.parts), "normalized relative path")
    need(not name.lower().endswith(".npz") and "truth" not in path.name.lower(), "forbidden data role")
    return name

def file_record(row):
    need(type(row) is dict and set(row) == {"bytes", "sha256"}, "file identity fields")
    need(type(row["bytes"]) is int and 0 <= row["bytes"] <= FILE_CAP, "file identity byte cap")
    need(type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"]), "SHA shape")

def read_raw(path, cap, progress, label):
    need(type(cap) is int and 0 <= cap <= FILE_CAP, "read cap")
    event = {"label": label, "attempted": True, "completed": False, "bytes_returned": 0}
    progress.setdefault("file_events", []).append(event)
    progress["file_reads_attempted"] = progress.get("file_reads_attempted", 0) + 1
    progress.setdefault("file_reads_completed", 0)
    progress.setdefault("instrumented_read_bytes", 0)
    started, cpu = time.perf_counter(), time.process_time()
    try:
        need(not path.is_symlink() and path.is_file(), "regular non-symlink file")
        with path.open("rb") as stream:
            raw = stream.read(cap + 1)
        event["bytes_returned"] = len(raw)
        progress["instrumented_read_bytes"] += len(raw)
        need(len(raw) <= cap, "read cap plus probe rejected")
        event["completed"] = True
        progress["file_reads_completed"] += 1
        return raw
    except BaseException as error:
        event.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        event.update(wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu)

def read_bound(base, name, record, progress, stage):
    relative(name); file_record(record)
    path = base / name
    need(path.resolve().is_relative_to(base.resolve()), "bound path stays in extracted bundle")
    raw = read_raw(path, record["bytes"], progress, stage + ":" + name)
    need(identity(raw) == record, "bound source/input changed: " + name)
    return raw

def scan(base, files, progress, stage, cache=()):
    need(type(files) is dict and 1 <= len(files) <= 64, "source roster cap")
    found, cached, errors = {}, {}, {}
    for name, row in sorted(files.items()):
        try:
            raw = read_bound(base, name, row, progress, stage)
            found[name] = identity(raw)
            if name in cache:
                cached[name] = raw
        except BaseException as error:
            errors[name] = {"error_type": type(error).__name__, "error": str(error)}
    return found, cached, errors

def pretty(value):
    return json.dumps(encode(value), sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"

def write_json(directory, name, value):
    need(Path(name).name == name, "artifact basename")
    raw = pretty(value)
    need(len(raw) <= FILE_CAP, "artifact byte cap")
    with (directory / name).open("xb") as stream:
        need(stream.write(raw) == len(raw), "short artifact write")
        stream.flush(); os.fsync(stream.fileno())
    return identity(raw)

class Journal:
    """Create-only bounded JSONL; existing records stay when later work fails."""
    def __init__(self, path):
        self.stream = path.open("xb")
        self.bytes = self.attempted = self.completed = 0
        self.cap = 1048576

    def __call__(self, value):
        self.attempted += 1
        need(self.attempted <= 512, "journal entry cap")
        raw = canonical(value) + b"\n"
        need(len(raw) <= 4096 and self.bytes + len(raw) <= self.cap, "journal byte cap")
        written = self.stream.write(raw)
        self.bytes += written
        need(written == len(raw), "short journal write")
        self.stream.flush()
        self.completed += 1

    def close(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()

