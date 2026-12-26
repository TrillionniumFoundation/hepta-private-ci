"""Bounded descriptor-based I/O for the fixed Agentd read-only observation."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import PurePosixPath
import json
import os
import stat
import time

LIMITS = {
    "H_seconds": 180, "work_seconds": 150, "final_seconds": 170,
    "memory_bytes": 1073741824, "cpu_percent": 100,
    "read_bytes": 2147483648, "read_calls": 200000,
    "metadata_calls": 1000000, "opens": 600000,
    "write_bytes": 100663296, "write_calls": 512, "fsync_calls": 128,
    "one_output_bytes": 33554432, "output_files": 32,
    "files_per_tree": 100000, "directories_per_tree": 30000,
    "tree_logical_bytes": 12884901888, "path_depth": 40,
    "PIDs_per_sample": 16384, "matched_PIDs": 256,
    "fd_links_per_sample": 32768, "proc_stat_bytes": 4096,
    "proc_fdinfo_bytes": 4096, "proc_maps_bytes": 262144,
}
START = time.monotonic()
DEADLINE = START + LIMITS["work_seconds"]
COUNTS = {k: 0 for k in ("read_bytes", "read_calls", "metadata_calls", "opens",
                         "write_bytes", "write_calls", "fsync_calls")}
CLEANUP, OUTPUTS = [], {}
ACTIVE = LAST_FILE = None


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def tick():
    need(time.monotonic() < DEADLINE, "observation_deadline")


def charge(key, amount=1):
    tick()
    need(type(amount) is int and 0 <= amount <= LIMITS[key] - COUNTS[key],
         "reserved_" + key)
    COUNTS[key] += amount


def error(exc):
    return {"type": type(exc).__name__, "message": str(exc), "operation": ACTIVE}


def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def valid_pin(value):
    return (type(value) is dict and set(value) == {"bytes", "sha256"} and
            type(value["bytes"]) is int and 0 <= value["bytes"] <= 100663296 and
            type(value["sha256"]) is str and len(value["sha256"]) == 64 and
            set(value["sha256"]) <= set("0123456789abcdef"))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")


def decode(raw):
    def unique(rows):
        out = {}
        for key, value in rows:
            need(key not in out, "duplicate_JSON_key")
            out[key] = value
        return out
    def bad_constant(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)


def rel(name):
    need(type(name) is str and name and "\0" not in name and "\\" not in name and
         len(name.encode("utf-8")) <= 1024, "bounded_relative_path")
    path = PurePosixPath(name)
    need(not path.is_absolute() and str(path) == name and
         len(path.parts) <= LIMITS["path_depth"] and
         all(p not in ("", ".", "..") for p in path.parts), "exact_relative_components")
    return path


def absolute(name):
    need(type(name) is str and name.startswith("/") and
         str(PurePosixPath(name)) == name, "exact_absolute_path")
    rel(name[1:])
    return name


def close(fd):
    try:
        os.close(fd)
    except BaseException as exc:
        CLEANUP.append(error(exc))


def opened(name, flags, parent=None, mode=0o600):
    charge("opens")
    return os.open(name, flags, mode, dir_fd=parent)


def stated(name=None, parent=None, fd=None):
    charge("metadata_calls")
    return os.fstat(fd) if fd is not None else os.stat(name, dir_fd=parent, follow_symlinks=False)


@contextmanager
def parent(path):
    absolute(path)
    parts = PurePosixPath(path).parts
    fd = opened("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        for part in parts[1:-1]:
            next_fd = opened(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, fd)
            old, fd = fd, next_fd
            close(old)
        yield fd, parts[-1]
    finally:
        close(fd)


@contextmanager
def directory(path):
    with parent(path) as (up, name):
        before = stated(name, up)
        need(stat.S_ISDIR(before.st_mode), "plain_directory:" + path)
        fd = opened(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, up)
        try:
            need(stamp(stated(fd=fd)) == stamp(before), "opened_directory_identity:" + path)
            yield fd, before
            need(stamp(stated(name, up)) == stamp(stated(fd=fd)), "directory_path_identity:" + path)
        finally:
            close(fd)


def block(fd, amount):
    tick()
    need(0 < amount <= LIMITS["read_bytes"] - COUNTS["read_bytes"], "reserved_read_bytes")
    charge("read_calls")
    raw = os.read(fd, amount)
    COUNTS["read_bytes"] += len(raw)
    return raw


def read(path, expected=None, keep=False, limit=33554432, single=True):
    global ACTIVE, LAST_FILE
    ACTIVE = {"kind": "full_file", "path": path}
    LAST_FILE = {"path": path, "complete": False, "bytes_read": 0}
    digest, pieces, total = sha256(), [], 0
    with parent(path) as (up, name):
        st = stated(name, up)
        need(stat.S_ISREG(st.st_mode) and (st.st_nlink == 1 or not single) and
             0 <= st.st_size <= limit, "ordinary_bounded_file:" + path)
        fd = opened(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, up)
        try:
            need(stamp(stated(fd=fd)) == stamp(st), "file_open_identity:" + path)
            while total < st.st_size:
                raw = block(fd, min(1048576, st.st_size - total))
                need(raw, "premature_EOF:" + path)
                total += len(raw)
                digest.update(raw)
                LAST_FILE["bytes_read"] = total
                if keep:
                    pieces.append(raw)
            need(block(fd, 1) == b"", "full_EOF:" + path)
            need(stamp(stated(fd=fd)) == stamp(st) == stamp(stated(name, up)),
                 "file_read_identity:" + path)
        finally:
            close(fd)
    actual = {"bytes": total, "sha256": digest.hexdigest()}
    LAST_FILE.update(complete=True, pin=actual, metadata=stamp(st))
    need(expected is None or actual == expected, "full_file_pin:" + path)
    return actual, b"".join(pieces), stamp(st)


def link(name, parent_fd):
    charge("metadata_calls")
    value = os.readlink(name, dir_fd=parent_fd)
    need(len(value.encode("utf-8", "surrogateescape")) <= 4096, "bounded_symlink_text")
    return value


def proc_read(path, cap):
    global ACTIVE
    ACTIVE = {"kind": "proc_file", "path": path}
    need(path.startswith("/proc/") and cap <= 262144, "fixed_proc_read")
    parts, total = [], 0
    with parent(path) as (up, name):
        fd = opened(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, up)
        try:
            while True:
                raw = block(fd, min(16384, cap + 1 - total))
                if not raw:
                    break
                total += len(raw)
                need(total <= cap, "bounded_proc_file:" + path)
                parts.append(raw)
        finally:
            close(fd)
    return b"".join(parts)


def inventory(root, state, allowed_links=None):
    global ACTIVE
    allowed_links = {} if allowed_links is None else allowed_links
    state.update(root=root, complete=False, files={}, directories={},
                 logical_bytes=0, allocated_bytes=0, start_ns=time.monotonic_ns())
    def walk(fd, prefix, depth):
        global ACTIVE
        need(depth <= LIMITS["path_depth"], "tree_depth")
        before = stated(fd=fd)
        key = prefix or "."
        state["directories"][key] = {"metadata": stamp(before), "blocks": before.st_blocks}
        need(len(state["directories"]) <= LIMITS["directories_per_tree"], "tree_directory_count")
        charge("metadata_calls")
        charge("opens")  # reserve scandir(fd) directory-handle duplication
        entries = os.scandir(fd)
        try:
            names = []
            for entry in entries:
                tick()
                names.append(entry.name)
                need(len(names) <= LIMITS["files_per_tree"] + LIMITS["directories_per_tree"],
                     "one_directory_entry_bound")
        finally:
            try:
                entries.close()
            except BaseException as exc:
                CLEANUP.append(error(exc))
        for name in sorted(names):
            relative = name if not prefix else prefix + "/" + name
            rel(relative)
            ACTIVE = {"kind": "inventory", "path": root + "/" + relative}
            st = stated(name, fd)
            if stat.S_ISDIR(st.st_mode):
                child = opened(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, fd)
                try:
                    need(stamp(stated(fd=child)) == stamp(st), "tree_child_open_identity")
                    walk(child, relative, depth + 1)
                    need(stamp(stated(name, fd)) == stamp(stated(fd=child)), "tree_child_path_identity")
                finally:
                    close(child)
            else:
                row = {"metadata": stamp(st), "blocks": st.st_blocks}
                if stat.S_ISREG(st.st_mode):
                    row["kind"] = "regular"
                elif stat.S_ISLNK(st.st_mode) and relative in allowed_links:
                    row.update(kind="symlink", target=link(name, fd))
                    need(row["target"] == allowed_links[relative] and
                         stamp(stated(name, fd)) == stamp(st), "exact_allowed_link")
                else:
                    raise RuntimeError("unexpected_tree_type:" + root + "/" + relative)
                state["files"][relative] = row
                state["logical_bytes"] += st.st_size
                state["allocated_bytes"] += 512 * st.st_blocks
                need(len(state["files"]) <= LIMITS["files_per_tree"] and
                     state["logical_bytes"] <= LIMITS["tree_logical_bytes"], "tree_file_and_size_cap")
        need(stamp(stated(fd=fd)) == stamp(before), "directory_changed_during_inventory:" + key)
    with directory(root) as (fd, initial):
        walk(fd, "", 0)
        need(stamp(stated(fd=fd)) == stamp(initial), "inventory_root_stable")
    state.update(complete=True, end_ns=time.monotonic_ns())
    return state


def mkdir_output(root, name):
    rel(name)
    need("/" not in name, "one_new_output_directory")
    with directory(root) as (fd, _):
        charge("metadata_calls")
        os.mkdir(name, 0o700, dir_fd=fd)
        charge("fsync_calls")
        os.fsync(fd)


def put(output, name, value):
    global ACTIVE
    cleanup_before = len(CLEANUP)
    rel(name)
    need("/" not in name and name not in OUTPUTS and len(OUTPUTS) < LIMITS["output_files"],
         "unique_output_name")
    raw = encoded(value)
    need(len(raw) <= LIMITS["one_output_bytes"] and
         len(raw) <= LIMITS["write_bytes"] - COUNTS["write_bytes"], "bounded_new_evidence")
    ACTIVE = {"kind": "create_only_evidence", "path": output + "/" + name}
    with directory(output) as (fd, _):
        out = opened(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, fd)
        try:
            count = 0
            while count < len(raw):
                charge("write_calls")
                wrote = os.write(out, raw[count:])
                need(wrote > 0, "positive_output_write")
                count += wrote
                COUNTS["write_bytes"] += wrote
            charge("fsync_calls")
            os.fsync(out)
        finally:
            close(out)
        charge("fsync_calls")
        os.fsync(fd)
    actual, reread, _ = read(output + "/" + name, pin(raw), True, LIMITS["one_output_bytes"])
    need(reread == raw, "output_full_readback")
    OUTPUTS[name] = actual
    need(len(CLEANUP) == cleanup_before, "output_complete_without_new_close_error")
    return actual
