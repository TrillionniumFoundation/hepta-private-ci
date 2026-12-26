"""Exact-unit samples plus explicitly incomplete cwd diagnostics; fixed-source and protected-evidence gates remain mandatory."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import time
import byte_inputs as bio
from byte_inputs import require, check_time, read_block, close_one, IO
OLD_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1")

UNITS = ("hepta-runtime-job-1a2abe23064-d253-23c4a.service",
         "hepta-runtime-job-1a2ac34f445-d253-24746.service",
         "hepta-runtime-job-1a2ac571375-d253-24c04.service",
         "hepta-runtime-job-1a2ac7d69b3-d253-25131.service",
         "hepta-runtime-job-1a2ac9afafe-d253-255a5.service",
         "hepta-runtime-job-1a2acd38444-d253-25d05.service",
         "hepta-runtime-job-1a2ad0c387d-d253-262d4.service",
         "hepta-runtime-job-1a2ad3eda56-d253-266e8.service",
         "hepta-runtime-job-1a2ad708b9a-d253-26c75.service",
         "hepta-runtime-job-1a2adadcc24-d253-27436.service",
         "hepta-runtime-job-1a2add19e00-d253-27838.service",
         "hepta-runtime-job-1a2adec04af-d253-27b47.service",
         "hepta-runtime-job-1a2ae1653c2-d253-28017.service",
         "hepta-runtime-job-1a2ae4441ed-d253-28524.service",
         "hepta-runtime-job-1a2ae7d222e-d253-28ba2.service",
         "hepta-runtime-job-1a2aeb55947-d253-29212.service",
         "hepta-runtime-job-1a2aed8650a-d253-29549.service",
         "hepta-runtime-job-1a2af053c97-d253-29971.service",
         "hepta-runtime-job-1a2af20dcea-d253-29bed.service",
         "hepta-runtime-job-1a2af254e3e-d253-29c3a.service")
ROOTS = (OLD_ROOT, Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v3"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v4"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v5"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v7"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v8"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v9"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v10"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v11"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v14"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v15"),
         Path("/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1"),
         Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16"),
         Path("/home/qian-qi/.cache/ndu-worker-v16-borrow-hostdeps-282018167c22-v1"),
         Path("/home/qian-qi/.cache/ndu-worker-v16-remaining33-282018167c22-v1"))
UID = 1000
PID_CAP, ENTRY_CAP = 4096, 8192
CGROUP_CAP, CWD_CAP = 16384, 8192
OBSERVATIONS = []


def cgroup_bytes(path, deadline):
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    primary = None
    try:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "proc_cgroup_regular")
        data = bytearray()
        while True:
            part = read_block(stream, min(4096, CGROUP_CAP + 1 - len(data)), deadline)
            data.extend(part)
            require(len(data) <= CGROUP_CAP, "proc_cgroup_returned_cap")
            if not part:
                return bytes(data)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_one(stream, primary)


def cgroup_scope(raw, pid, row):
    lines = [line.split(":", 2) for line in raw.decode("utf-8", "strict").splitlines()]
    require(lines and all(len(x) == 3 and x[0].isdecimal() and x[2].startswith("/")
                          for x in lines), "proc_cgroup_exact_format")
    hits = [unit for unit in UNITS if any(unit in x[2].split("/") for x in lines)]
    for unit in hits:
        require(len(row["matches"]) < 64, "proc_match_record_cap")
        row["matches"].append({"pid": pid, "kind": "exact_unit_cgroup", "unit": unit})
    require(not hits, "no_current_exact_bound_unit")
    return lines


def cwd_diagnostic(path, pid, row, deadline):
    check_time(deadline)
    require(IO["read_calls"] < bio.READ_CALL_CAP and
            CWD_CAP <= bio.READ_CAP - IO["read_bytes"], "proc_readlink_reservation")
    IO["read_calls"] += 1
    row["readlink_attempts"] += 1
    try:
        cwd = os.readlink(path)
    except PermissionError as exc:
        row["cwd_permission_denied"] += 1
        row["cwd_coverage_complete"] = False
        require(len(row["cwd_unknown"]) < 64, "proc_cwd_unknown_record_cap")
        row["cwd_unknown"].append({"pid": pid, "uid_scope": UID,
            "type": type(exc).__name__, "errno": exc.errno,
            "returned_bytes": None, "bound_unit_cgroup_checked_absent": True})
        return None
    count = len(os.fsencode(cwd))
    IO["read_bytes"] += count
    row["readlink_returns"] += 1
    row["readlink_bytes"] += count
    require(count <= CWD_CAP and IO["read_bytes"] <= bio.READ_CAP,
            "proc_readlink_returned_cap")
    row["cwd_read"] += 1
    return cwd


def record_cwd_match(cwd, pid, row):
    if cwd is None:
        return
    checked = cwd.removesuffix(" (deleted)")
    for root in ROOTS:
        if checked == str(root) or checked.startswith(str(root) + "/"):
            require(len(row["matches"]) < 64, "proc_match_record_cap")
            row["matches"].append({"pid": pid, "kind": "retained_root_cwd",
                                   "root": str(root), "cwd": cwd})


def observe(label, deadline):
    require(label in ("before_warm", "before_compile") and
            label == ("before_warm" if len(OBSERVATIONS) == 0 else "before_compile") and
            len(OBSERVATIONS) < 2, "two_ordered_current_observations")
    row = {"label": label, "complete": False, "sampled_not_atomic": True,
           "historical_process_group_absent": False, "exact_units": list(UNITS),
           "cwd_scope_uid": UID, "roots": [str(p) for p in ROOTS], "started_ns": time.monotonic_ns(),
           "cwd_coverage_complete": True, "cwd_permission_denied": 0, "cwd_unknown": [],
           "fixed_snapshot_checks_required": True, "proves_no_retained_root_writer": False,
           "directory_entries": 0, "pids_enumerated": 0, "cgroups_read": 0,
           "cwd_read": 0, "other_uid_cwd_not_read": 0, "vanished": 0,
           "readlink_attempts": 0, "readlink_returns": 0, "readlink_bytes": 0,
           "matches": [], "first_error": None, "identity_sha256": None}
    OBSERVATIONS.append(row)
    before_io, digest = dict(IO), sha256()
    local_deadline = min(deadline, time.monotonic() + 10)
    try:
        require(os.getuid() == os.geteuid() == UID, "same_unprivileged_owner_uid")
        pids = []
        scan, primary = os.scandir("/proc"), None
        try:
            for entry in scan:
                check_time(local_deadline)
                row["directory_entries"] += 1
                require(row["directory_entries"] <= ENTRY_CAP, "proc_directory_entry_cap")
                if entry.name.isascii() and entry.name.isdecimal():
                    require(len(entry.name) <= 10 and len(pids) < PID_CAP, "proc_pid_cap")
                    pids.append(int(entry.name))
                    row["pids_enumerated"] = len(pids)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            close_one(scan, primary)
        row["pids_enumerated"] = len(pids)
        for pid in sorted(pids):
            check_time(local_deadline)
            path = Path("/proc") / str(pid)
            try:
                st = path.lstat()
                require(stat.S_ISDIR(st.st_mode), "ordinary_proc_pid_directory")
                identity = (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid)
                raw = cgroup_bytes(path / "cgroup", local_deadline)
                row["cgroups_read"] += 1
                cgroup_scope(raw, pid, row)
                cwd, cwd_state = None, "other_uid_not_read"
                if st.st_uid == UID:
                    cwd = cwd_diagnostic(path / "cwd", pid, row, local_deadline)
                    cwd_state = "permission_unknown" if cwd is None else "read"
                    record_cwd_match(cwd, pid, row)
                else:
                    row["other_uid_cwd_not_read"] += 1
                after = path.lstat()
                require(identity == (after.st_dev, after.st_ino, after.st_mode,
                                     after.st_uid, after.st_gid), "proc_observed_identity_stable")
                digest.update(json.dumps([pid, identity, sha256(raw).hexdigest(),
                    cwd_state, None if cwd is None else sha256(os.fsencode(cwd)).hexdigest()],
                    separators=(",", ":")).encode() + b"\n")
                require(len(row["matches"]) <= 64, "proc_match_record_cap")
            except (FileNotFoundError, ProcessLookupError):
                row["vanished"] += 1
        require(not row["matches"], "no_observed_bound_unit_or_readable_same_uid_retained_root_match")
        row.update(complete=True, identity_sha256=digest.hexdigest())
    except BaseException as exc:
        row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        row["elapsed_ns"] = time.monotonic_ns() - row["started_ns"]
        row["IO_delta"] = {k: IO[k] - before_io[k] for k in before_io}
    return row
