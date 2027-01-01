"""Bounded data retention; never calls an owner, model, solver, or Work.check."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
from completion_supervisor import FirstError

TOTAL, SINGLE, FILES = 128 << 20, 64 << 20, 1024


def raw(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def need(ok, code):
    if not ok:
        raise ValueError(code)


def clock(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("EXTERNAL_RETENTION_DEADLINE")


def close(obj, failure, phase):
    if obj is not None:
        try:
            obj.close()
        except BaseException as error:
            failure.remember(phase, error)


def stable(row):
    return (row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)


def read(path, cap, deadline=None):
    fd, failure, pieces, count = None, FirstError(), [], 0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
             "REGULAR_BOUNDED_FILE")
        while count <= before.st_size:
            if deadline is not None:
                clock(deadline)
            part = os.read(fd, min(65536, before.st_size + 1 - count))
            if not part:
                break
            pieces.append(part)
            count += len(part)
        after = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        need(count == before.st_size and stable(before) == stable(after) == stable(named),
             "STABLE_EXACT_FILE")
    except BaseException as error:
        failure.remember("read", error)
    finally:
        failure.close("read_close", fd)
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    return b"".join(pieces)


def virtual(path):
    fd, failure, data = None, FirstError(), bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        need(stat.S_ISREG(os.fstat(fd).st_mode), "VIRTUAL_REGULAR_FILE")
        while len(data) <= 65536:
            block = os.read(fd, min(4096, 65537 - len(data)))
            if not block:
                break
            data.extend(block)
        need(len(data) <= 65536, "VIRTUAL_EOF_CAP")
    except BaseException as error:
        failure.remember("virtual_read", error)
    finally:
        failure.close("virtual_close", fd)
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    return bytes(data).decode("ascii").strip()


def own_cgroup():
    found = [s.split(":", 2)[2] for s in virtual("/proc/self/cgroup").splitlines()
             if s.startswith("0::")]
    need(len(found) == 1 and ".." not in Path(found[0]).parts, "OWN_CGROUP_PATH")
    root = Path("/sys/fs/cgroup") / found[0].lstrip("/")
    values = {key: virtual(root / key) for key in
              ("cpu.max", "memory.max", "memory.current", "memory.events")}
    quota, period = values["cpu.max"].split()
    need(quota != "max" and int(quota) == int(period)
         and values["memory.max"] == "2147483648", "OWN_CPU1_MEMORY2G")
    need(sorted(os.sched_getaffinity(0)) == [0], "CPU0")
    return {"path": found[0], "files": values}


def put(path, data, cap=SINGLE, deadline=None):
    need(type(data) is bytes and len(data) <= cap, "WRITE_BYTES_CAP")
    if deadline is not None:
        clock(deadline)
    fd, failure = None, FirstError()
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        offset = 0
        while offset < len(data):
            if deadline is not None:
                clock(deadline)
            count = os.write(fd, memoryview(data)[offset:offset + 65536])
            need(count > 0, "WRITE_PROGRESS")
            offset += count
        os.fsync(fd)
    except BaseException as error:
        failure.remember("write", error)
    finally:
        failure.close("write_close", fd)
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)


def identity(path, cap=SINGLE, deadline=None):
    data = read(path, cap, deadline)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def inventory(root, deadline=None):
    rows = []
    for path in sorted(Path(root).rglob("*")):
        if deadline is not None:
            clock(deadline)
        mode = path.lstat().st_mode
        need(not stat.S_ISLNK(mode), "INVENTORY_SYMLINK")
        if stat.S_ISDIR(mode):
            continue
        need(stat.S_ISREG(mode) and len(rows) < FILES, "INVENTORY_TYPE_OR_COUNT")
        rows.append({"path": path.relative_to(root).as_posix(), **identity(path, deadline=deadline)})
    return rows


def snapshot(root, pins, deadline):
    rows = inventory(root, deadline)
    expected = sorted(({k: row[k] for k in ("path", "bytes", "sha256")} for row in pins),
                      key=lambda row: Path(row["path"]).parts)
    need(rows == expected, "EXACT_SOURCE_SET_AND_BYTES")
    return rows


class Retainer:
    """Flat create-only byte files; repeated references are explicit aliases."""
    def __init__(self, root, deadline, occupied_bytes, occupied_files):
        self.root, self.deadline = Path(root), deadline
        self.root.mkdir(mode=0o700)
        self.total, self.files = occupied_bytes, occupied_files
        self.rows, self.aliases, self.cache = [], [], {}
        self.attempts, self.started = 0, time.monotonic_ns()
        self.started_cpu = time.process_time_ns()
        self.codec_calls = 0

    def add(self, label, data, declared=None, provenance="retained_original_bytes"):
        clock(self.deadline)
        need(type(label) is str and len(label) <= 2048 and type(data) is bytes,
             "RETENTION_LABEL_OR_BYTES")
        need(len(data) <= SINGLE and len(self.aliases) < 8192, "RETENTION_ALIAS_OR_SINGLE_CAP")
        digest = hashlib.sha256(data).hexdigest()
        key = (len(data), digest)
        previous = self.cache.get(key)
        if previous is not None:
            need(previous[1] == data, "HASH_COLLISION_CONTENT_CHECK")
            name = previous[0]
        else:
            # Reserve 8 MiB and 24 files for the index, outer receipts, logs and manifest.
            need(self.files + 1 <= FILES - 24 and self.total + len(data) <= TOTAL - (8 << 20),
                 "INCLUSIVE_RETAINED_PREFIX_CAP")
            self.attempts += 1
            name = "R%04d.bin" % self.attempts
            row = {"path": "retained/" + name, "bytes": len(data),
                   "sha256": digest, "complete": False}
            self.rows.append(row)
            self.files += 1
            self.total += len(data)
            put(self.root / name, data, deadline=self.deadline)
            row["complete"] = True
            self.cache[key] = (name, data)
        alias = {"label": label, "path": "retained/" + name, "bytes": len(data),
                 "sha256": digest, "declared": declared, "provenance": provenance}
        self.aliases.append(alias)
        if declared is not None:
            need(declared.get("bytes", len(data)) in (None, len(data))
                 and declared.get("sha256", digest) in (None, digest), "ORIGINAL_DECLARED_IDENTITY")
        return {"raw_ref": alias["path"], "bytes": len(data), "sha256": digest}

    def index(self):
        return {"schema": "hepta.bank-composition.retained-byte-index.v1",
                "rows": self.rows, "aliases": self.aliases,
                "accounted_bytes_before_index": self.total,
                "accounted_files_before_index": self.files,
                "codec_calls": self.codec_calls,
                "retention_elapsed_ns": time.monotonic_ns() - self.started,
                "retention_cpu_ns": time.process_time_ns() - self.started_cpu,
                "source_name_is_never_a_filesystem_path": True,
                "logical_work_is_not_charged_or_reset_by_retention": True}
