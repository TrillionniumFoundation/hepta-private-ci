"""Exact official Actions interpreter deployment; no generic guard is relaxed.

Only the fixed running interpreter may have its group/other write bits cleared.
No parent directory or scientific input is chmodded. SOURCE_ONLY until admission.
"""
import os
from pathlib import Path
import platform
import stat
import sys

from acceptance_common import create_bytes, create_json, error, need, pin, read_exact

EXE = Path("/opt/hostedtoolcache/Python/3.13.18/x64/bin/python3.13")
EXE_PIN = {"bytes": 17752,
           "sha256": "5d782b88e6d48cc376d3e4b890539876ccaf7235acb1a265b7880ba471432cba"}
EXPECTED_UID = 1001
ALLOWED_BEFORE = (0o777, 0o755)
TARGET_MODE = 0o755


def stat_record(s):
    return {"dev": s.st_dev, "ino": s.st_ino, "uid": s.st_uid, "gid": s.st_gid,
            "nlink": s.st_nlink, "mode": stat.S_IMODE(s.st_mode),
            "mode_octal": oct(stat.S_IMODE(s.st_mode)),
            "regular": stat.S_ISREG(s.st_mode), "directory": stat.S_ISDIR(s.st_mode),
            "bytes": s.st_size, "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns}


def stable(s):
    return (s.st_dev, s.st_ino, s.st_uid, s.st_gid, s.st_nlink,
            s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def unchanged_except_mode_ctime(a, b):
    return (a.st_dev, a.st_ino, a.st_uid, a.st_gid, a.st_nlink, a.st_size, a.st_mtime_ns) == (
        b.st_dev, b.st_ino, b.st_uid, b.st_gid, b.st_nlink, b.st_size, b.st_mtime_ns)


def parents():
    rows = []
    for path in reversed(EXE.parents):
        s = path.lstat()
        need(stat.S_ISDIR(s.st_mode) and s.st_uid in (0, EXPECTED_UID),
             "SETUP_PARENT_TYPE_OR_OWNER")
        rows.append({"path": str(path), **stat_record(s)})
    return rows


def read_fixed_fd(fd, io):
    io["exe_lseek_attempted"] = io.get("exe_lseek_attempted", 0) + 1
    os.lseek(fd, 0, os.SEEK_SET)
    io["exe_lseek_returned"] = io.get("exe_lseek_returned", 0) + 1
    chunks, size = [], 0
    while True:
        io["exe_read_attempted"] = io.get("exe_read_attempted", 0) + 1
        b = os.read(fd, EXE_PIN["bytes"] + 1 - size)
        io["exe_read_returned"] = io.get("exe_read_returned", 0) + 1
        io["exe_read_bytes_returned"] = io.get("exe_read_bytes_returned", 0) + len(b)
        size += len(b)
        need(size <= EXE_PIN["bytes"], "EXACT_EXECUTABLE_SIZE_CAP")
        if not b:
            break
        chunks.append(b)
    raw = b"".join(chunks)
    need(pin(raw) == EXE_PIN, "EXACT_EXECUTABLE_BYTES")
    return raw


def deploy_exact_interpreter(out, record):
    """A single admitted, create-only deployment action; never retries fchmod."""
    record.update(schema="pft.exact-setup-python-deployment.v1", status="entered",
        executable=str(EXE), expected=EXE_PIN, expected_uid=EXPECTED_UID,
        fchmod_attempted=False, fchmod_returned=False, fchmod_calls=0,
        metadata_fsync_attempted=False, metadata_fsync_returned=False,
        postcondition_verified=False, original_read_exact_passed=False,
        fd_closed=False, parent_fd_closed=False, errors=[], io={},
        no_retry=True, parent_directories_modified=False,
        historical_failed_run_stat_inferred=False,
        trust_scope="Managed ephemeral Actions runner; parent directories may be writable. Not OS attestation.")
    fd = parent_fd = None
    failed = False
    try:
        need(sys.platform == "linux" and sys.implementation.name == "cpython" and
             platform.machine() == "x86_64" and platform.python_version() == "3.13.18" and
             os.getuid() == os.geteuid() == EXPECTED_UID,
             "EXACT_SETUP_RUNTIME_AND_OWNER")
        need(Path(sys.executable).resolve(strict=True) == EXE and
             EXE.resolve(strict=True) == EXE, "EXACT_SETUP_EXECUTABLE_PATH")
        before = EXE.lstat()
        mode = stat.S_IMODE(before.st_mode)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_uid == EXPECTED_UID and before.st_size == EXE_PIN["bytes"] and
             mode in ALLOWED_BEFORE, "EXACT_SETUP_BEFORE_STAT")
        record["before_lstat"] = stat_record(before)
        record["parents_before"] = parents()
        parent_fd = os.open(EXE.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        need(stable(os.fstat(parent_fd)) == stable(EXE.parent.lstat()), "SETUP_PARENT_FD")
        record["parent_fd_before"] = stat_record(os.fstat(parent_fd))
        fd = os.open(EXE.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent_fd)
        initial = os.fstat(fd)
        need(stable(before) == stable(initial), "SETUP_LEAF_OPEN_IDENTITY")
        proc_path = os.readlink("/proc/self/exe")
        proc = os.stat("/proc/self/exe")
        need(proc_path == str(EXE) and stable(proc) == stable(initial),
             "RUNNING_EXECUTABLE_IDENTITY")
        record["proc_self_exe_before"] = {"target": proc_path, **stat_record(proc)}
        raw_before = read_fixed_fd(fd, record["io"])
        need(stable(initial) == stable(os.fstat(fd)) == stable(EXE.lstat()),
             "SETUP_BEFORE_READ_CHANGED")
        record["before_bytes"] = pin(raw_before)
        create_bytes(out / "PYTHON_EXE_BEFORE.bin", raw_before, EXE_PIN["bytes"], record["io"])
        record["planned_mode"] = oct(mode & ~0o022)
        need(mode & ~0o022 == TARGET_MODE, "ONLY_CLEAR_GROUP_OTHER_WRITE")
        create_json(out / "INTERPRETER_BEFORE.json", record, 65536, record["io"])
        record["before_evidence_durable"] = True
        if mode == 0o777:
            record["fchmod_attempted"] = True
            record["fchmod_calls"] = 1
            os.fchmod(fd, mode & ~0o022)
            record["fchmod_returned"] = True
            record["metadata_fsync_attempted"] = True
            os.fsync(fd)
            record["metadata_fsync_returned"] = True
        else:
            record["already_exact_mode"] = True
        after = os.fstat(fd)
        need(unchanged_except_mode_ctime(initial, after) and stat.S_ISREG(after.st_mode) and
             stat.S_IMODE(after.st_mode) == TARGET_MODE and after.st_nlink == 1,
             "SETUP_AFTER_STAT")
        need(stable(after) == stable(EXE.lstat()) == stable(os.stat("/proc/self/exe")) and
             os.readlink("/proc/self/exe") == str(EXE), "SETUP_AFTER_PATH_AND_PROC")
        raw_after = read_fixed_fd(fd, record["io"])
        need(raw_after == raw_before and stable(after) == stable(os.fstat(fd)) ==
             stable(EXE.lstat()), "SETUP_AFTER_BYTES_OR_IDENTITY")
        record["parents_after"] = parents()
        need(record["parents_after"] == record["parents_before"] and
             stable(os.fstat(parent_fd)) == stable(EXE.parent.lstat()),
             "SETUP_PARENT_CHANGED")
        record["after_fstat"] = stat_record(after)
        record["after_lstat"] = stat_record(EXE.lstat())
        record["proc_self_exe_after"] = {"target": os.readlink("/proc/self/exe"),
                                        **stat_record(os.stat("/proc/self/exe"))}
        record["after_bytes"] = pin(raw_after)
        create_bytes(out / "PYTHON_EXE_AFTER.bin", raw_after, EXE_PIN["bytes"], record["io"])
        # The original common reader, with its original no-write/nlink/owner guards.
        strict = read_exact(EXE, EXE_PIN, cap=EXE_PIN["bytes"], io=record["io"], system=True)
        need(strict == raw_after, "ORIGINAL_READER_BYTE_BINDING")
        record["original_read_exact_passed"] = True
        record["postcondition_verified"] = True
        create_json(out / "INTERPRETER_AFTER.json", record, 65536, record["io"])
    except BaseException as exc:
        failed = True
        record["status"] = "deployment_failed_or_incomplete"
        record["errors"].append(error(exc, "exact_interpreter_deployment"))
        raise
    finally:
        for name, handle in (("fd", fd), ("parent_fd", parent_fd)):
            if handle is not None:
                try:
                    os.close(handle)
                    record[name + "_closed"] = True
                except BaseException as exc:
                    record["errors"].append(error(exc, name + "_close"))
                    if not failed:
                        failed = True
        record["mutation_outcome"] = (
            "not_attempted" if not record["fchmod_attempted"] else
            "returned_postcondition_verified" if record["fchmod_returned"] and
                record["postcondition_verified"] else "attempted_not_fully_verified")
        record["status"] = ("deployment_verified" if not failed and
            record["postcondition_verified"] and record["fd_closed"] and
            record["parent_fd_closed"] else "deployment_failed_or_incomplete")
    need(record["status"] == "deployment_verified", "DEPLOYMENT_CLOSE_OR_POSTCONDITION")
    return dict(EXE_PIN)
