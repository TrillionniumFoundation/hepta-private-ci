"""Create-only nineteen-file natural source stage; no model imports or execution."""
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-cloud-v2-20261214-v1/muni-natural-quality-v2")
SOURCE = "sources_precision_publication_20261217_v1"
CLOSURE = "source-closure_precision_publication_20261217_v1.json"
RECEIPT = "source-stage_precision_publication_20261217_v1.json"
EXPECTED_CLOSURE = "e88cda304471862ef4fbf70d0c6b12cf3df0b7bc"
KEY = "ndu-natural-source19-stage-20261217-v1"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def read_regular(directory, name, cap):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError("Not a bounded unlinked regular input: "+name)
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(cap+1)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise RuntimeError("File changed during read: "+name)
        if len(raw) != before.st_size:
            raise RuntimeError("Read length mismatch: "+name)
        return raw
    finally:
        os.close(fd)


def create(directory, name, raw):
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    started = time.monotonic()
    data = json.loads(sys.stdin.buffer.read(1024**2+1))
    closure_raw = data["closure_raw"].encode()
    if identity(closure_raw)["git_blob"] != EXPECTED_CLOSURE:
        raise ValueError("Wrong frozen source closure")
    closure = json.loads(closure_raw)
    rows = closure["files"]
    if len(rows) != 19 or len(data["files"]) != 19 or sum(r["bytes"] for r in rows) != 142649:
        raise ValueError("Exact nineteen-file closure required")
    expected = {r["name"]: r for r in rows}
    if set(expected) != set(data["files"]):
        raise ValueError("Source member set mismatch")
    raw_files = {}
    for name, row in expected.items():
        p = PurePosixPath(name)
        if p.is_absolute() or any(x in ("", ".", "..") for x in p.parts) or len(p.parts) > 2:
            raise ValueError("Unsafe member path")
        if len(p.parts) == 2 and p.parts[0] != "upstream":
            raise ValueError("Unexpected source subdirectory")
        raw = data["files"][name].encode()
        if identity(raw) != {k: row[k] for k in ("bytes", "sha256", "git_blob")}:
            raise ValueError("Frozen source bytes differ: "+name)
        raw_files[name] = raw
    rootfd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    sourcefd = None
    report = {"schema": "hepta.natural-source19-remote-stage.v1", "complete": False,
              "execution_request_id": KEY, "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "source_root": str(ROOT/SOURCE), "closure": identity(closure_raw),
              "files": [], "model_calls": 0, "scientific_runs": 0, "automatic_retries": 0,
              "helper_git_blob": data["helper_git_blob"], "historical_files_before": {}, "historical_files_after": {}}
    try:
        for name in (SOURCE, CLOSURE, RECEIPT, RECEIPT+".tmp"):
            try:
                os.stat(name, dir_fd=rootfd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise FileExistsError("Create-only destination already exists: "+name)
        for name, pin in data["historical"].items():
            actual = identity(read_regular(rootfd, name, pin["bytes"]))
            if actual != pin:
                raise ValueError("Historical file differs: "+name)
            report["historical_files_before"][name] = actual
        create(rootfd, RECEIPT, (json.dumps(report, indent=2)+"\n").encode())
        os.mkdir(SOURCE, 0o700, dir_fd=rootfd)
        sourcefd = os.open(SOURCE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=rootfd)
        os.mkdir("upstream", 0o700, dir_fd=sourcefd)
        create(rootfd, CLOSURE, closure_raw)
        for name, raw in raw_files.items():
            create(sourcefd, name, raw)
        names = sorted(p.relative_to(ROOT/SOURCE).as_posix() for p in (ROOT/SOURCE).rglob("*") if p.is_file())
        if names != sorted(expected):
            raise RuntimeError("Staged member set differs")
        for name in names:
            actual = identity(read_regular(sourcefd, name, expected[name]["bytes"]))
            if actual != {k: expected[name][k] for k in ("bytes", "sha256", "git_blob")}:
                raise RuntimeError("Staged readback differs: "+name)
            report["files"].append({"name": name, "path": str(ROOT/SOURCE/name), **actual})
        for name, pin in data["historical"].items():
            report["historical_files_after"][name] = identity(read_regular(rootfd, name, pin["bytes"]))
        if report["historical_files_after"] != report["historical_files_before"]:
            raise RuntimeError("Historical inputs changed")
        report.update(complete=True, source_count=len(names), source_bytes=sum(len(v) for v in raw_files.values()),
                      elapsed_seconds=time.monotonic()-started)
        final = (json.dumps(report, indent=2, allow_nan=False)+"\n").encode()
        create(rootfd, RECEIPT+".tmp", final)
        os.replace(RECEIPT+".tmp", RECEIPT, src_dir_fd=rootfd, dst_dir_fd=rootfd)
        observed = read_regular(rootfd, RECEIPT, len(final))
        if observed != final:
            raise RuntimeError("Final stage receipt differs")
        print(json.dumps({"complete": True, "receipt": str(ROOT/RECEIPT), **identity(final),
                          "source_count": 19, "source_bytes": 142649, "model_calls": 0}), flush=True)
        return 0
    except Exception:
        print(json.dumps({"complete": False, "error": traceback.format_exc(), "model_calls": 0}), flush=True)
        return 4
    finally:
        if sourcefd is not None:
            os.close(sourcefd)
        os.close(rootfd)


if __name__ == "__main__":
    raise SystemExit(main())
