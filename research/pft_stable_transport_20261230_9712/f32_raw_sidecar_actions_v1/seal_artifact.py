"""Metadata-only final retention gate; never invokes compiler or controls."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time

START = time.monotonic()
CPU = time.process_time()
NAMESPACE = "pft971240-f32-raw-sidecar-actions-v1"
MiB = 1 << 20

def need(ok, code):
    if not ok:
        raise ValueError(code)

def deadline(_signum=None, _frame=None):
    if _signum is not None or time.monotonic() - START > 30:
        raise TimeoutError("SEAL_WALL")

def identity(path, cap):
    deadline()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_size <= cap, "SEAL_FILE_CAP")
        h, n = hashlib.sha256(), 0
        while True:
            deadline()
            b = os.read(fd, 65536)
            if not b:
                break
            n += len(b)
            need(n <= cap, "SEAL_READ_CAP")
            h.update(b)
        z = os.fstat(fd)
        key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(key(a) == key(z) and n == a.st_size, "SEAL_CHANGED")
        return {"bytes": n, "sha256": h.hexdigest()}
    finally:
        os.close(fd)

def main():
    run = os.environ.get("GITHUB_RUN_ID", "")
    need(re.fullmatch(r"[0-9]{1,24}", run) is not None, "SEAL_RUN_ID")
    root = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    out = root / (NAMESPACE + "-" + run)
    record = {"schema": "pft.f32-raw.sidecar.artifact-seal.v1", "full": False,
              "inventory_complete": False, "entries": [], "errors": [],
              "logical_upload_bytes": 0, "control_calls": 0, "models": 0}
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(30)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.nice(15 - os.getpriority(os.PRIO_PROCESS, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (256 * MiB, 256 * MiB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * MiB, 2 * MiB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        pending = [(out / "retained", "retained"), (out / "public", "public")]
        examined = 0
        while pending:
            folder, label = pending.pop()
            if not folder.exists():
                record["errors"].append({"code": "MISSING_DIRECTORY", "directory": label})
                continue
            for path in sorted(folder.iterdir(), key=lambda p: p.name):
                deadline()
                examined += 1
                need(examined <= 4096, "SEAL_ENTRY_CAP")
                s = path.lstat()
                name = label + "/" + path.name
                if stat.S_ISDIR(s.st_mode):
                    pending.append((path, name))
                elif stat.S_ISREG(s.st_mode):
                    item = identity(path, 128 * MiB)
                    record["logical_upload_bytes"] += item["bytes"]
                    record["entries"].append({"path": name, "type": "regular", **item})
                elif stat.S_ISLNK(s.st_mode):
                    target = path.resolve(strict=True)
                    need(target.is_relative_to(out / "retained/cases"), "SEAL_LINK_SCOPE")
                    item = identity(target, MiB)
                    record["logical_upload_bytes"] += item["bytes"]
                    record["entries"].append({"path": name, "type": "link",
                        "target_text": os.readlink(path), "followed_upload_identity": item})
                else:
                    need(False, "SEAL_FILE_TYPE")
                need(record["logical_upload_bytes"] <= 255 * MiB, "SEAL_TOTAL_CAP")
        for suffix in ("owner.stdout", "owner.stderr"):
            path = root / (NAMESPACE + "-" + run + "." + suffix)
            if path.exists():
                item = identity(path, MiB)
                record["logical_upload_bytes"] += item["bytes"]
                record["entries"].append({"path": suffix, "type": "regular", **item})
        need(record["logical_upload_bytes"] <= 255 * MiB, "SEAL_TOTAL_CAP")
        record["inventory_complete"] = True
        record["full"] = not record["errors"]
    except BaseException as error:
        record["errors"].append({"type": type(error).__name__,
            **({"code": str(error)[:128]} if isinstance(error, ValueError) else {})})
    record["cpu_seconds_encoding_cutoff"] = time.process_time() - CPU
    record["wall_seconds_encoding_cutoff"] = time.monotonic() - START
    record["max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    encoded = (json.dumps(record, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    need(len(encoded) <= MiB, "SEAL_RECEIPT_CAP")
    path = root / (NAMESPACE + "-" + run + ".ARTIFACT_SEAL.json")
    with path.open("xb") as f:
        f.write(encoded)
        f.flush()
        os.fsync(f.fileno())
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="ascii") as f:
        f.write("full=" + ("true" if record["full"] else "false") + "\n")
    print("PFT_F32_RAW_ARTIFACT_SEAL_BEGIN", flush=True)
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()
    print("PFT_F32_RAW_ARTIFACT_SEAL_END", flush=True)
    signal.alarm(0)
    return 0 if record["full"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
