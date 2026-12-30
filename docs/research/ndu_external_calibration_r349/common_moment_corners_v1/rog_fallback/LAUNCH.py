"""HeptaRuntime ROG fallback: one genuinely isolated frozen science child."""
import time
STARTED = time.monotonic()
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import subprocess
import sys
import tarfile

CAPSULE_PIN = {"bytes": 521878, "sha256": "4a0c109ab2debdb4da80e4213c965bd372886d60f43154b90327ff3688a3dbc5"}
CONFIG_SHA = "918ca228b4694a104a2058e8557fd917d67f5e4525b5d075950d61660351a70e"
ROOT = Path.cwd() / "r349_corner_cloud_282018_v1"
ARTIFACT = Path.cwd() / "R349_CORNERS_EVIDENCE.tar.gz"
MAX_READ = 32 * 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
READ_BYTES = 0
ERRORS = []
READS = []
WRITES = []
CHILD = None
STATUS = {"schema": "hepta.r349.corner-cloud-adapter.v1", "complete": False,
          "scientific_entries": 0, "science_child_returncode": None,
          "scientific_child_start_attempts": 0,
          "scientific_entry_scope": "launched frozen launcher; kernel counts remain in original child evidence",
          "scientific_menu_changed": False, "adopt": False,
          "compute_route": "hepta-runtime-operator-rog-fallback-v1",
          "bounds": {"child_seconds": 120, "child_science_seconds": 90,
                     "adapter_seconds": 160, "concurrent_processes": 2,
                     "per_process_AS_bytes": 1073741824,
                     "adapter_CPU_soft_hard": [140, 145],
                     "child_CPU_soft_hard": [110, 115]},
          "source_before": [], "source_after": []}


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def meta(st):
    return {key: str(getattr(st, "st_" + key)) for key in
            ("dev", "ino", "mode", "nlink", "uid", "gid", "size", "mtime_ns", "ctime_ns")}


def error(exc, where):
    row = {"where": where, "type": type(exc).__name__, "message": None}
    ERRORS.append(row)
    try:
        row["message"] = str(exc)[:8192]
    except BaseException:
        pass


def deadline():
    if time.monotonic() - STARTED >= 155:
        raise TimeoutError("frozen adapter finalization deadline")


def read(path, cap=MAX_FILE, expected=None):
    global READ_BYTES
    deadline()
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    primary = None
    try:
        before = meta(os.fstat(fd))
        size = int(before["size"])
        if not stat.S_ISREG(int(before["mode"])) or not 0 <= size <= cap:
            raise ValueError("bounded regular file required")
        if READ_BYTES + size + 1 > MAX_READ:
            raise ValueError("adapter total read cap")
        READ_BYTES += size + 1
        chunks, total = [], 0
        while True:
            deadline()
            part = os.read(fd, min(65536, size + 1 - total))
            if not part:
                break
            total += len(part)
            chunks.append(part)
            if total > size:
                raise ValueError("file grew")
        data = b"".join(chunks)
        after = meta(os.fstat(fd))
        row = {"path": str(path), **pin(data), "before": before, "after": after}
        READS.append(row)
        if before != after or total != size:
            raise ValueError("same-fd identity changed")
        if expected is not None and pin(data) != {k: expected[k] for k in ("bytes", "sha256")}:
            raise ValueError("original byte pin mismatch")
        return data, row
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            error(exc, "read-close:" + str(path))
            if primary is None:
                raise


def write(path, data, mode=0o400):
    deadline()
    if len(data) >= 4 * 1024 * 1024:
        raise ValueError("adapter single write cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
    row = {"path": str(path), "expected": pin(data), "written": 0, "fsync": False, "closed": False}
    WRITES.append(row)
    primary = None
    try:
        while row["written"] < len(data):
            deadline()
            n = os.write(fd, data[row["written"]:])
            if n <= 0:
                raise OSError("write made no progress")
            row["written"] += n
        os.fsync(fd)
        row["fsync"] = True
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
            row["closed"] = True
        except BaseException as exc:
            error(exc, "write-close:" + str(path))
            if primary is None:
                raise


def expected_outputs():
    names = {n + ".json" for n in ("RUN_STARTED", "COMMON_E0_MODEL", "POOLED_ROOT1_TRANSFER",
             "ORIGINAL_V3_BOUND_ROWS", "COMMON_ANCHOR", "ALL_NEW_BOUNDS_FROZEN", "SAVED_TRUTH_AUDIT", "RESULT")}
    names.add("ROOT_AUDIT.jsonl")
    for c in range(2):
        for s in range(2):
            for action in ("cheap", "balanced", "quality"):
                stem = "after." + str(c) + "." + str(s) + "--" + action
                names.add("HULL_" + stem + ".json")
                for direction in ("min", "max"):
                    names.add("EXTREMUM_" + stem + "--" + direction + ".json")
    for seed in (39001, 39002):
        for n in (64, 4096):
            stem = str(seed) + "_" + str(n)
            names.add("ROOT_" + stem + "_0.json")
            for i in range(2):
                for j in range(2):
                    names.add("CORNER_" + stem + "_" + str(i) + "_" + str(j) + ".json")
    if len(names) != 65:
        raise ValueError("fixed named output inventory")
    return names


def expired(signum, frame):
    raise TimeoutError("adapter lifetime or CPU ceiling")


def main():
    global CHILD
    capsule_path = None
    capsule_before = None
    deployed = []
    original_members = {}
    for kind, limit in ((resource.RLIMIT_AS, (1073741824, 1073741824)),
                        (resource.RLIMIT_CPU, (140, 145)),
                        (resource.RLIMIT_FSIZE, (4194304, 4194304))):
        old = resource.getrlimit(kind)
        if old[1] != resource.RLIM_INFINITY and old[1] < limit[1]:
            raise ValueError("normal profile cannot provide declared adapter ceilings")
        resource.setrlimit(kind, limit)
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, STARTED + 160 - time.monotonic()))
    try:
        private = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        capsule_path = private / "CAPSULE.tar.gz"
        packed, capsule_before = read(capsule_path, 1024 * 1024, CAPSULE_PIN)
        STATUS["private_input_before"] = capsule_before
        ROOT.mkdir(exist_ok=False)
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
            raw = stream.read(4 * 1024 * 1024 + 1)
        if len(raw) != 1157120:
            raise ValueError("whole original capsule tar size")
        original_members["CAPSULE.original.tar.gz"] = packed
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            seen, end = set(), 0
            for entry in archive:
                name, path = entry.name, PurePosixPath(entry.name)
                if (name in seen or path.is_absolute() or not entry.isfile() or entry.issparse()
                        or entry.pax_headers or "\\" in name or any(p in ("", ".", "..") for p in name.split("/"))
                        or entry.size > MAX_FILE):
                    raise ValueError("exact regular capsule member")
                seen.add(name)
                if len(seen) > 25:
                    raise ValueError("capsule member count cap")
                with archive.extractfile(entry) as stream:
                    data = stream.read(entry.size + 1)
                if len(data) != entry.size:
                    raise ValueError("capsule member size")
                destination = ROOT / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                write(destination, data)
                unused, identity = read(destination, expected=pin(data))
                deployed.append(identity)
                end = max(end, entry.offset_data + ((entry.size + 511) // 512) * 512)
        if len(seen) != 25 or any(raw[end:]):
            raise ValueError("complete capsule inventory and trailing zeros")
        STATUS["source_before"] = deployed
        argv = [sys.executable, "-I", "-B", str(ROOT / "source/launch.py"), str(ROOT / "CONFIG.json"),
                str(ROOT / "inputs"), str(ROOT / "output"), CONFIG_SHA]
        STATUS["argv"] = argv
        STATUS["adapter_runtime"] = {"executable": sys.executable, "version": sys.version, "flags": str(sys.flags)}
        with (ROOT / "child.stdout.original.txt").open("xb") as stdout, (ROOT / "child.stderr.original.txt").open("xb") as stderr:
            STATUS["scientific_child_start_attempts"] = 1
            CHILD = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                     env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
            STATUS["scientific_entries"] = 1
            STATUS["science_child_pid"] = CHILD.pid
            STATUS["science_child_returncode"] = CHILD.wait(timeout=min(120, STARTED + 150 - time.monotonic()))
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        if STATUS["science_child_returncode"] != 0:
            raise RuntimeError("original science child failed; no replay")
    except BaseException as exc:
        error(exc, "adapter-entry")
    finally:
        if CHILD is not None and CHILD.poll() is None:
            try:
                CHILD.kill()
                STATUS["science_child_returncode"] = CHILD.wait(timeout=3)
                STATUS["owned_child_killed"] = True
            except BaseException as exc:
                error(exc, "owned-child-cleanup")
        for old in deployed + ([capsule_before] if capsule_before is not None else []):
            try:
                unused, after = read(old["path"], expected=old)
                STATUS["source_after"].append(after)
                if old != after:
                    raise ValueError("original source or private input changed")
            except BaseException as exc:
                error(exc, "immutable-after")
        try:
            present = set()
            output = ROOT / "output"
            if output.exists():
                present = {p.name for p in output.iterdir()}
                if not present <= expected_outputs():
                    raise ValueError("undeclared scientific output")
            STATUS["missing_science_outputs"] = sorted(expected_outputs() - present)
            for name in sorted(present):
                data, identity = read(output / name)
                original_members["output/" + name] = data
            for name in ("child.stdout.original.txt", "child.stderr.original.txt"):
                if (ROOT / name).exists():
                    data, identity = read(ROOT / name)
                    original_members[name] = data
            if STATUS["science_child_returncode"] == 0:
                child_summary = json.loads(original_members["child.stdout.original.txt"])
                result = json.loads(original_members["output/RESULT.json"])
                started = json.loads(original_members["output/RUN_STARTED.json"])
                if (not child_summary["complete"] or not result["complete"] or not result["science_complete"]
                        or STATUS["missing_science_outputs"] or not started["runtime"]["isolated"]
                        or not started["runtime"]["dont_write_bytecode"]):
                    raise ValueError("complete child return and genuine -I -B must join")
                STATUS["child_summary"] = child_summary
                STATUS["science_complete"] = True
            STATUS["complete"] = not ERRORS and STATUS.get("science_complete", False)
        except BaseException as exc:
            error(exc, "named-collection")
        try:
            STATUS.update({"errors": ERRORS, "reads": READS, "writes": WRITES,
                           "read_reserved_bytes": READ_BYTES, "elapsed_seconds_before_archive": time.monotonic() - STARTED})
            STATUS["complete"] = STATUS["complete"] and not ERRORS
            original_members["ADAPTER_STATUS.json"] = (json.dumps(STATUS, sort_keys=True, separators=(",", ":")) + "\n").encode()
            index = {"schema": "hepta.r349.corner-cloud-archive-index.v1", "excludes_itself": True,
                     "files": [{"name": n, **pin(d)} for n, d in sorted(original_members.items())]}
            original_members["ARCHIVE_INDEX.json"] = (json.dumps(index, sort_keys=True, separators=(",", ":")) + "\n").encode()
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for name, data in sorted(original_members.items()):
                    deadline()
                    if buf.tell() + len(data) > 24 * 1024 * 1024:
                        raise ValueError("collected archive expanded cap")
                    entry = tarfile.TarInfo(name)
                    entry.size, entry.mode, entry.mtime = len(data), 0o400, 0
                    archive.addfile(entry, io.BytesIO(data))
            packed = gzip.compress(buf.getvalue(), compresslevel=6, mtime=0)
            write(ARTIFACT, packed, mode=0o600)
            actual, identity = read(ARTIFACT, 4 * 1024 * 1024, pin(packed))
            STATUS["artifact"] = {**pin(actual), "members": len(original_members), "path": str(ARTIFACT)}
        except BaseException as exc:
            error(exc, "archive-collection")
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except BaseException as exc:
            error(exc, "adapter-alarm-clear")
        summary = {"schema": STATUS["schema"], "complete": STATUS["complete"] and not ERRORS,
                   "scientific_entries": STATUS["scientific_entries"], "science_complete": STATUS.get("science_complete", False),
                   "science_child_returncode": STATUS["science_child_returncode"],
                   "artifact": STATUS.get("artifact"), "errors": ERRORS,
                   "elapsed_seconds": time.monotonic() - STARTED, "adopt": False}
        print(json.dumps(summary, sort_keys=True, separators=(",", ":")), flush=True)
    if not summary["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
