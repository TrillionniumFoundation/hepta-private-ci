"""Stage frozen R353 files and copy two immutable prior archives; no science."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def metadata(st):
    return {k: str(getattr(st, "st_" + k)) for k in
            ("dev", "ino", "mode", "nlink", "uid", "gid", "size", "mtime_ns", "ctime_ns")}

def read(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or first.st_size != expected["bytes"]:
            raise ValueError("input file type/size")
        chunks, remaining = [], first.st_size
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                raise EOFError("source short read")
            chunks.append(block)
            remaining -= len(block)
        data = b"".join(chunks)
        last = os.fstat(fd)
        if metadata(first) != metadata(last) or pin(data) != {
                k: expected[k] for k in ("bytes", "sha256")}:
            raise ValueError("input identity changed")
        return data, metadata(last)
    finally:
        os.close(fd)

def write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(data):
            count = os.write(fd, data[offset:])
            if count <= 0:
                raise OSError("write made no progress")
            offset += count
        os.fchmod(fd, 0o400)
        os.fsync(fd)
    finally:
        os.close(fd)
    actual, identity = read(path, pin(data))
    if actual != data:
        raise ValueError("whole staged file readback")
    return {"path": str(path), **pin(actual), "metadata": identity}

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

raw = sys.stdin.buffer.read(1024 * 1024 + 1)
if len(raw) > 1024 * 1024:
    raise ValueError("staging declaration byte cap")
payload = json.loads(raw, object_pairs_hook=unique)
if payload["schema"] != "hepta.r353.root-source-staging.v1":
    raise ValueError("staging schema")
root = Path(payload["root"])
if str(root) != "/home/qian-qi/ndu-initial-baseline-r353-282018-v1":
    raise ValueError("fixed isolated staging root")
if root.parent.resolve(strict=True) != root.parent:
    raise ValueError("canonical staging parent")
names = [r["name"] for r in payload["writes"]] + [r["name"] for r in payload["copies"]]
if len(names) != len(set(names)) or any(Path(n).name != n or n in ("", ".", "..") for n in names):
    raise ValueError("unique plain file names")
prepared = []
for row in payload["writes"]:
    data = row["content"].encode("utf-8")
    if pin(data) != {k: row[k] for k in ("bytes", "sha256")}:
        raise ValueError("declared source bytes")
    prepared.append((row, data))
parents = []
for row in payload["copies"]:
    data, identity = read(row["source"], row)
    parents.append({"name": row["name"], "source": row["source"], **pin(data),
                    "before": identity})
    prepared.append((row, data))
manifest_row = next(r for r in payload["writes"] if r["name"] == "private-input-manifest.json")
manifest = json.loads(manifest_row["content"], object_pairs_hook=unique)
expected_files = []
for name in ("r353-source.json", "R350_SAVED_INPUTS.original.tar.gz", "R350_EVIDENCE.original.tar.gz"):
    row = next(r for r, _ in prepared if r["name"] == name)
    expected_files.append({"name": name, "path": str(root / name),
                           "bytes": row["bytes"], "sha256": row["sha256"]})
if manifest != {"schema": "hepta-private-input-manifest-v1",
                "owning_task": payload["request_id"], "is_private": True,
                "license_name": "private-task-research", "total_bytes": 4667898,
                "files": expected_files}:
    raise ValueError("exact private manifest declaration")
root.mkdir(mode=0o700, exist_ok=False)
published = []
for row, data in prepared:
    published.append(write(root / row["name"], data))
for row, report in zip(payload["copies"], parents):
    _, identity = read(row["source"], row)
    report["after"] = identity
    report["unchanged"] = report["before"] == identity
    if not report["unchanged"]:
        raise ValueError("original parent changed after copy")
fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    os.fsync(fd)
finally:
    os.close(fd)
result = {"schema": "hepta.r353.root-source-staging.actual.v1", "complete": True,
          "root": str(root), "request_id": payload["request_id"],
          "source_head": payload["source_head"], "source_bundle": payload["source_bundle"],
          "declaration": pin(raw), "published": published, "parents": parents,
          "scientific_calls": 0, "compute_plan_execute_calls": 0,
          "original_inputs_unchanged": True}
sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
sys.stdout.flush()
