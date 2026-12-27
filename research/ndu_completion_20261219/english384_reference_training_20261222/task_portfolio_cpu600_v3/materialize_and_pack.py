"""Materialize the fixed packer/package once, then run its bounded transport work."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
sys.dont_write_bytecode = True

def need(value, message):
    if not value:
        raise RuntimeError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "regular read bound")
        parts, size = [], 0
        while True:
            block = os.read(fd, min(65536, cap + 1 - size))
            if not block:
                break
            size += len(block)
            need(size <= cap, "read cap")
            parts.append(block)
        after = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size",
                  "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(before, key) == getattr(after, key) == getattr(named, key)
                 for key in fields) and size == before.st_size, "stable full read")
        return b"".join(parts)
    finally:
        os.close(fd)

raw = sys.stdin.buffer.read((1 << 20) + 1)
need(0 < len(raw) <= 1 << 20, "bounded complete stdin")
config = json.loads(raw)
need(config["schema"] == "hepta.FIT64.task-cpu600-packer-materialization.v2"
     and config["source_version"] == 3,
     "fixed materialization schema")
root = Path(config["root"])
need(str(root) == "/home/qian-qi/.cache/ndu-colab-task272-pack-282018-v3"
     and root.parent.resolve(strict=True) == root.parent
     and not os.path.lexists(root), "fresh canonical private root")
python = Path(config["expected_python"]["path"])
need(str(python) == sys.executable
     and pin(read_regular(python.resolve(strict=True), 32 << 20))["sha256"]
     == config["expected_python"]["sha256"], "qualified SDK interpreter")
files = config["files"]
need([item["name"] for item in files] == ["pack_task_cpu600.py", "BUILD_PACKAGE.json"],
     "exact two materialization inputs")
bodies = {}
for item in files:
    body = item["content"].encode("utf-8")
    need(pin(body) == item["pin"] and len(body) < 2 << 20, "source pin")
    bodies[item["name"]] = body
package = json.loads(bodies["BUILD_PACKAGE.json"])
need(package["packer"]["pin"] == files[0]["pin"]
     and package["packer"]["content"].encode("utf-8") == bodies["pack_task_cpu600.py"],
     "package selects exactly this packer")
compile(bodies["pack_task_cpu600.py"], str(root / "pack_task_cpu600.py"), "exec")
os.umask(0o077)
root.mkdir(mode=0o700)
written = {}
for item in files:
    path = root / item["name"]
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        count = stream.write(bodies[item["name"]])
        need(count == len(bodies[item["name"]]), "complete source write")
        stream.flush()
        os.fsync(stream.fileno())
    observed = read_regular(path, 2 << 20)
    need(observed == bodies[item["name"]]
         and stat.S_IMODE(path.stat().st_mode) == 0o600, "full private source readback")
    written[item["name"]] = pin(observed)
for directory in (root, root.parent):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
print(json.dumps({"schema": "hepta.FIT64.task-cpu600-packer-materialized.v2", "source_version": 3,
                  "complete": True, "root": str(root), "input": pin(raw),
                  "written": written, "packer_syntax_compilations": 1,
                  "scientific_calls": 0}, sort_keys=True), flush=True)
os.execv(str(python), [str(python), "-I", "-S", "-B",
    str(root / "pack_task_cpu600.py"), "--package", str(root / "BUILD_PACKAGE.json"),
    "--package-sha256", files[1]["pin"]["sha256"], "--output", str(root / "packed")])
