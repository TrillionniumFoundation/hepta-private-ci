"""POSIX persistence and byte-admission primitives for bounded scientific jobs."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path


def checks_enabled():
    if not __debug__ or sys.flags.optimize != 0:
        raise RuntimeError("scientific checks require an interpreter with assertions enabled")


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(item):
    raw=Path(item["path"]).read_bytes()
    if pin(raw)!={k:item[k] for k in ("bytes","sha256")}:
        raise ValueError("input byte identity mismatch: "+item["path"])
    return raw


def sync_dir(path):
    descriptor=os.open(str(path),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(descriptor)
    finally:os.close(descriptor)


def write_bytes(path,raw):
    with Path(path).open("xb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    sync_dir(Path(path).parent)
    if Path(path).read_bytes()!=raw:raise IOError("complete artifact readback")
    return pin(raw)


def json_bytes(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def save(path,value):
    return write_bytes(path,json_bytes(value))


def event(path,kind,**fields):
    raw=json_bytes(dict(event=kind,monotonic_seconds=time.monotonic(),**fields))
    created=not Path(path).exists()
    with Path(path).open("ab") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    if created:sync_dir(Path(path).parent)
