"""Bounded qualification I/O and immutable source/input identities; no model imports."""
import hashlib
import json
import os
from pathlib import Path
import resource
import time
import traceback

MAX_JSON = 4 * 1024 * 1024
SCHEMA = "hepta.copy-three-qualification.v1"

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def decoded(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out: raise ValueError("duplicate evidence JSON key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda value: (
        _ for _ in ()).throw(ValueError("nonfinite evidence JSON")))

def read(path, pin=None, maximum=MAX_JSON, empty=False):
    path = Path(path)
    if path.is_symlink() or not path.is_file(): raise ValueError("regular qualified file")
    before = path.stat()
    if not (0 if empty else 1) <= before.st_size <= maximum: raise ValueError("file size bound")
    raw = path.read_bytes(); after = path.stat()
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
    if any(getattr(before, k) != getattr(after, k) for k in keys) or len(raw) != before.st_size:
        raise ValueError("input changed while reading")
    if pin is not None and identity(raw) != pin: raise ValueError("exact frozen file differs")
    return raw

def write(path, value, raw=False, maximum=MAX_JSON):
    data = value if raw else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if type(data) is not bytes or len(data) > maximum: raise ValueError("bounded evidence")
    path = Path(path); path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    if read(path, maximum=maximum, empty=True) != data: raise ValueError("evidence readback")
    return identity(data)

def freeze_sources(repo, filename, expected):
    raw = read(filename, maximum=131072)
    if identity(raw)["sha256"] != expected: raise ValueError("external qualification freeze")
    obj = decoded(raw)
    if obj["schema"] != "hepta.copy-three-qualification-source.v1":
        raise ValueError("qualification source schema")
    observed = {}
    for row in obj["files"]:
        rel = Path(row["relative_path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) != row["relative_path"]:
            raise ValueError("canonical repository source")
        path = Path(repo)/rel
        if str(path) in observed: raise ValueError("duplicate source")
        pin = {k: row[k] for k in ("bytes", "sha256")}
        read(path, pin, maximum=131072); observed[str(path)] = pin
    return identity(raw), obj, observed

def check_after(observed):
    for filename, pin in observed.items(): read(filename, pin, maximum=max(MAX_JSON, pin["bytes"]))
    return dict(observed)

def resources(require=True):
    limit = list(resource.getrlimit(resource.RLIMIT_AS))
    fsize = list(resource.getrlimit(resource.RLIMIT_FSIZE))
    affinity = sorted(os.sched_getaffinity(0)); own = str(os.getpid())
    groups = [line.split("::", 1)[1] for line in Path("/proc/self/cgroup").read_text().splitlines()
              if line.startswith("0::")]
    if len(groups) != 1: raise ValueError("one actual cgroup v2 membership")
    root = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    mem = (root/"memory.max").read_text().strip()
    membership = own in (root/"cgroup.procs").read_text().split()
    row = dict(as_bytes=limit, fsize_bytes=fsize, affinity=affinity, memory_max=mem,
        own_pid_present=membership, cpu_max=(root/"cpu.max").read_text().strip())
    if require and (limit != [16*1024**3]*2 or fsize != [4*1024**2]*2 or len(affinity) != 1
                    or mem != str(2*1024**3) or not membership):
        raise ValueError("actual one CPU / AS16GiB / FSIZE4MiB / whole-tree cgroup2GiB required")
    return row

def preserve_failure(path, error, fields):
    report = {"schema": SCHEMA+".failure", "error_type": type(error).__name__,
        "error": str(error)[:1024], "traceback": traceback.format_exc(limit=12)[-8192:],
        "automatic_retry": False, "captured": {}, "retention_errors": {}}
    room = 1024*1024-16384
    for name, reader in fields.items():
        try:
            value = reader(); raw = canonical(value)
            if len(raw) > room: report["captured"][name] = {"omitted_identity": identity(raw)}
            else: report["captured"][name] = value; room -= len(raw)
        except BaseException as inner:
            report["retention_errors"][name] = type(inner).__name__+":"+str(inner)[:512]
    try: write(path, report, maximum=1024*1024)
    except BaseException as inner:
        report["retention_errors"]["failure_file"] = type(inner).__name__+":"+str(inner)[:512]
    return report

def bound_time(deadline):
    if time.monotonic() > deadline: raise TimeoutError("fixed complete qualification deadline")

def deep(value):
    return decoded(canonical(value))

def record(path,records,row):
    records.append(row)
    write(path/(str(len(records)-1).zfill(3)+".json"),row)
    return row
