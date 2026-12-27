"""Frozen offline history-scan qualification. New synthetic namespace only."""
import sys
import time
START = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import stat

ROOT = Path("/home/qian-qi/.cache/ndu-colab-history-scan-282018-v1")
SOURCE_NAMES = ("provision_history_scan.py", "qualify_history_scan.py")
REPORT = {"schema": "hepta.colab.history-scan.offline-wrapper.v1",
          "complete": False, "first_error": None, "late_errors": [],
          "source_reads": {}, "qualification_attempts": 0,
          "installed_source_mutations": 0, "provider_calls": 0}
OWNED = False
CODE = 1

def need(ok, rule):
    if not ok:
        raise ValueError(rule)

def tick():
    need(time.monotonic() - START < 55, "fixed wrapper deadline")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def metadata(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]

def fresh_write(path, raw):
    tick()
    need(path.parent == ROOT and len(raw) <= 1 << 20, "owned bounded output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        pos = 0
        while pos < len(raw):
            tick()
            n = os.write(fd, raw[pos:pos + 65536])
            need(n > 0, "positive bounded write")
            pos += n
        os.fsync(fd)
    finally:
        os.close(fd)

def exact_read(path, expected=None, limit=1 << 20):
    tick()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
             and before.st_nlink == 1 and not before.st_mode & 0o077
             and before.st_size <= limit, "private bounded regular file")
        parts, size = [], 0
        while True:
            tick()
            part = os.read(fd, min(65536, limit + 1 - size))
            size += len(part)
            need(size <= limit, "whole read cap")
            if not part:
                break
            parts.append(part)
        raw = b"".join(parts)
        need(metadata(before) == metadata(os.fstat(fd))
             == metadata(os.stat(path, follow_symlinks=False)),
             "stable named and fd identity")
        if expected is not None:
            need(pin(raw) == expected, "whole source pin")
        return raw, {"pin": pin(raw), "metadata": metadata(before)}
    finally:
        os.close(fd)

try:
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
         and __debug__ and len(sys.argv) == 2, "isolated exact invocation")
    resource.setrlimit(resource.RLIMIT_CPU, (50, 55))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    original_affinity = sorted(os.sched_getaffinity(0))
    need(original_affinity, "nonempty CPU affinity")
    os.sched_setaffinity(0, {original_affinity[0]})
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    need(0 < len(raw) <= 1 << 20 and hashlib.sha256(raw).hexdigest() == sys.argv[1],
         "complete fixed stdin source pack")
    pack = json.loads(raw)
    need(pack["schema"] == "hepta.colab.history-scan.offline-source-pack.v1"
         and pack["root"] == str(ROOT) and set(pack["files"]) == set(SOURCE_NAMES),
         "fixed materialization set")
    sources = {}
    for name in SOURCE_NAMES:
        item = pack["files"][name]
        value = item["content"].encode("utf-8")
        expected = {"bytes": item["bytes"], "sha256": item["sha256"]}
        need(pin(value) == expected, "source pack member")
        compile(value, str(ROOT / name), "exec")
        sources[name] = value, expected
    need(ROOT.parent.resolve(strict=True) == ROOT.parent and not ROOT.exists()
         and not ROOT.is_symlink(), "new private namespace only")
    disk = os.statvfs(ROOT.parent)
    need(disk.f_bavail * disk.f_frsize >= 80 << 20, "bounded synthetic disk headroom")
    os.umask(0o077)
    ROOT.mkdir(mode=0o700)
    OWNED = True
    for name, (value, expected) in sources.items():
        fresh_write(ROOT / name, value)
        _, observation = exact_read(ROOT / name, expected)
        REPORT["source_reads"][name] = {"before": observation}
    REPORT["pack"] = pin(raw)
    REPORT["runtime"] = {"executable": sys.executable, "version": sys.version,
                         "affinity": sorted(os.sched_getaffinity(0)),
                         "cpu_soft_hard": [50, 55], "address_space": 256 << 20,
                         "file_bytes": 2 << 20, "nofile": 64,
                         "elapsed_is_benchmark": False}
    sys.argv = [str(ROOT / "qualify_history_scan.py"),
                "--helper", str(ROOT / "provision_history_scan.py"),
                "--scratch", str(ROOT / "synthetic"),
                "--result", str(ROOT / "QUALIFICATION.json")]
    REPORT["qualification_attempts"] = 1
    returned = 0
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except SystemExit as exc:
        returned = exc.code
    need(type(returned) is int and returned in (0, 1), "qualification exit status")
    REPORT["qualification_exit_code"] = returned
    raw_result, observed_result = exact_read(ROOT / "QUALIFICATION.json", limit=32768)
    result = json.loads(raw_result)
    REPORT["qualification"] = observed_result
    REPORT["cases_recorded"] = result["cases_recorded"]
    REPORT["qualification_passed"] = result["passed"]
    need(returned == 0 and result["passed"] is True and result["cases_recorded"] == 17,
         "all frozen cases passed")
    CODE = 0
except BaseException as exc:
    REPORT["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:1200]}
finally:
    try:
        if OWNED:
            for name, (_, expected) in sources.items():
                _, observation = exact_read(ROOT / name, expected)
                REPORT["source_reads"][name]["after"] = observation
                need(observation == REPORT["source_reads"][name]["before"],
                     "unchanged source through qualification")
        tick()
    except BaseException as exc:
        REPORT["late_errors"].append({"type": type(exc).__name__,
                                      "message": str(exc)[:1200]})
        CODE = 1
    REPORT["complete"] = CODE == 0 and REPORT["first_error"] is None
    REPORT["elapsed_seconds"] = time.monotonic() - START
    if OWNED:
        try:
            receipt = canonical(REPORT)
            fresh_write(ROOT / "WRAPPER_RECEIPT.json", receipt)
            _, observation = exact_read(ROOT / "WRAPPER_RECEIPT.json", pin(receipt))
            REPORT["receipt_pin"] = observation["pin"]
        except BaseException as exc:
            CODE = 1
            REPORT["complete"] = False
            REPORT["late_errors"].append({"type": type(exc).__name__,
                                          "message": str(exc)[:1200]})
    print(canonical({"complete": CODE == 0, "first_error": REPORT["first_error"],
                     "late_errors": REPORT["late_errors"],
                     "qualification_attempts": REPORT["qualification_attempts"],
                     "cases_recorded": REPORT.get("cases_recorded"),
                     "root": str(ROOT), "receipt_pin": REPORT.get("receipt_pin")}).decode(),
          flush=True)
raise SystemExit(CODE)
