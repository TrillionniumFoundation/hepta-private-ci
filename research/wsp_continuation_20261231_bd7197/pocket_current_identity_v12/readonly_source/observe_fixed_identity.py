"""Read only the already identified Pocket trainer, fixed checkpoints, and one saved task log.
No SDK, model, tensor decoding, service action, file mutation, or child process.
"""
import os, sys, json, time, stat, hashlib, resource, signal, base64
START = time.monotonic()
CPU_START = time.process_time()
PID = 3370
BOOT = "363f0143-f344-4fca-9b6b-3e10bc4cf77b"
START_TICKS = 899
ROOT = "/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533"
JOB = "c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286"
PARENT = "/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3"
CHILD = ROOT + "/candidates/" + JOB + "/artifact"
FILES = [
    ("configured_parent_metadata", PARENT + "/candidate.json", 15726, "e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904"),
    ("configured_parent_adapter", PARENT + "/adapter.safetensors", 9572, "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73"),
    ("registered_child_metadata", CHILD + "/candidate.json", 219353, "4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9"),
    ("registered_child_adapter", CHILD + "/adapter.safetensors", 9988, "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"),
]
LOG = ROOT + "/control/logs/" + JOB + ".log"
COUNTS = {"bytes_read": 0, "open_attempts": 0, "open_returns": 0, "target_imports": 0,
          "model_calls": 0, "tensor_decodes": 0, "file_writes": 0, "subprocesses": 0}
READ_CAP = 524288
OUTPUT_CAP = 131072
def deadline(signum, frame):
    os._exit(124 if signum == signal.SIGALRM else 152)
signal.signal(signal.SIGALRM, deadline)
signal.signal(signal.SIGXCPU, deadline)
signal.setitimer(signal.ITIMER_REAL, 10.0)
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
def require(ok, message):
    if not ok:
        raise RuntimeError(message)
def snapshot(st):
    return {"dev": st.st_dev, "ino": st.st_ino, "size": st.st_size,
            "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns,
            "mode": stat.S_IMODE(st.st_mode), "regular": stat.S_ISREG(st.st_mode)}
def read_bounded(path, limit, offset=0, proc=False):
    require(type(limit) is int and 0 <= limit <= 262144, "READ_LIMIT")
    COUNTS["open_attempts"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    COUNTS["open_returns"] += 1
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode), "NOT_REGULAR")
        if not proc:
            require(before.st_nlink == 1, "LINK_COUNT")
        if offset:
            os.lseek(fd, offset, os.SEEK_SET)
        chunks, used = [], 0
        while used < limit:
            part = os.read(fd, min(16384, limit - used))
            if not part:
                break
            chunks.append(part)
            used += len(part)
            COUNTS["bytes_read"] += len(part)
            require(COUNTS["bytes_read"] <= READ_CAP, "TOTAL_READ_CAP")
        after = os.fstat(fd)
        if not proc:
            require(snapshot(before) == snapshot(after), "FILE_CHANGED_DURING_READ")
        return b"".join(chunks), snapshot(before), snapshot(after)
    finally:
        os.close(fd)
def proc_bytes(suffix, limit=16384):
    return read_bounded("/proc/" + str(PID) + suffix, limit, proc=True)[0]
def process_identity():
    raw = proc_bytes("/stat", 8192)
    right = raw.rfind(b")")
    require(right > 0, "PROC_STAT_FORMAT")
    fields = raw[right + 2:].split()
    require(len(fields) >= 20 and int(fields[19]) == START_TICKS, "PID_REUSED")
    require(int(raw.split(b"(", 1)[0]) == PID, "PID_MISMATCH")
    return {"pid": PID, "start_ticks": int(fields[19]), "state": fields[0].decode("ascii")}
report = {"schema": "hepta.pocket.current-identity-readonly-observation.v1",
          "mode": "FIXED_PATH_METADATA_AND_SAVED_LOG_ONLY",
          "started_unix_ns": time.time_ns(), "counts": COUNTS,
          "multi_file_atomic": False, "production_or_training_mutations": 0,
          "published_service_state_is_not_model_activity": True}
code = 1
try:
    boot = read_bounded("/proc/sys/kernel/random/boot_id", 128, proc=True)[0].decode("ascii").strip()
    require(boot == BOOT, "BOOT_ID_CHANGED")
    report["process_before"] = process_identity()
    argv = proc_bytes("/cmdline", 16384)
    require(len(argv) < 16384, "CMDLINE_CAP")
    report["private_process_argv"] = [x.decode("utf-8", "replace") for x in argv.split(b"\0") if x]
    rawstatus = proc_bytes("/status", 16384).decode("utf-8", "strict")
    report["process_status"] = {k: v.strip() for k, v in
        (line.split(":", 1) for line in rawstatus.splitlines() if ":" in line)
        if k in ("Name", "State", "Pid", "PPid", "Uid", "Threads", "VmRSS")}
    children = proc_bytes("/task/" + str(PID) + "/children", 4096).decode("ascii").strip()
    require(len(children) < 4096, "CHILD_LIST_CAP")
    child_pids = [int(x) for x in children.split()] if children else []
    require(len(child_pids) <= 32, "CHILD_COUNT_CAP")
    report["main_thread_child_pids"] = child_pids
    report["child_scope"] = "main-thread children only; not an all-thread or host process census"
    report["files"] = []
    for role, path, size, digest in FILES:
        raw, before, after = read_bounded(path, size + 1)
        observed = hashlib.sha256(raw).hexdigest()
        item = {"role": role, "path": path, "bytes": len(raw), "sha256": observed,
                "before": before, "after": after,
                "matches_fixed_research_bytes": len(raw) == size and observed == digest}
        require(item["matches_fixed_research_bytes"], "FIXED_FILE_IDENTITY_CHANGED")
        if path.endswith("/candidate.json"):
            obj = json.loads(raw)
            item["selected_manifest"] = {k: obj[k] for k in
                ("schema", "candidate_id", "parent_id", "generation", "created_at_ms",
                 "trained_until_ms", "training_started_at_ms", "training_completed_at_ms",
                 "adapter_sha256", "window", "action_head_trained",
                 "price_output_profile", "action_output_profile") if k in obj}
        report["files"].append(item)
    st = os.lstat(LOG)
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= 1048576, "SAVED_LOG_KIND_OR_SIZE")
    offset = max(0, st.st_size - 65536)
    raw, before, after = read_bounded(LOG, 65536, offset=offset)
    require(before == snapshot(st), "SAVED_LOG_CHANGED_BEFORE_OPEN")
    report["saved_task_log"] = {"path": LOG, "file_bytes": st.st_size,
        "offset": offset, "retained_bytes": len(raw), "retained_sha256": hashlib.sha256(raw).hexdigest(),
        "before": before, "after": after, "is_tail_only": offset > 0,
        "first_line_may_be_partial": offset > 0, "private_base64_tail": base64.b64encode(raw).decode("ascii"),
        "new_training_or_forward_executed": False}
    report["process_after"] = process_identity()
    report["status"] = "COMPLETED_READONLY_OBSERVATION"
    code = 0
except BaseException as exc:
    report["status"] = "FAILED_READONLY_OBSERVATION"
    report["error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
finally:
    report["counts"] = dict(COUNTS)
    report["ended_unix_ns"] = time.time_ns()
    report["wall_before_stdout_s"] = time.monotonic() - START
    report["cpu_interval_before_stdout_s"] = time.process_time() - CPU_START
    out = json.dumps(report, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
    require(len(out) <= OUTPUT_CAP, "OUTPUT_CAP")
    view = memoryview(out)
    while view:
        n = os.write(1, view)
        require(n > 0, "STDOUT_WRITE")
        view = view[n:]
raise SystemExit(code)
