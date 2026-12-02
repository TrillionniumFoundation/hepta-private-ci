"""Read-only proof of the original systemd job and its actual cgroup limits.

Importing performs no I/O. This module never starts, retries or changes any job.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

JOB_ROOT = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")
CGROUP_ROOT = Path("/sys/fs/cgroup")
JOB_PATTERN = re.compile(r"hepta-runtime-job-([0-9a-f]+-[0-9a-f]+-[0-9a-f]+)\.service")
STABLE_FIELDS = ("boot_id", "job_id", "unit", "cgroup_path", "cpu_quota", "memory_max_bytes",
                 "request_digest", "launch_nonce", "request_pin", "launch_pin")

def require(value, message):
    if not value:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate metadata JSON key")
            result[k] = v
        return result
    def bad(value):
        raise RuntimeError("nonfinite metadata JSON literal")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def bounded(path, maximum):
    with Path(path).open("rb") as stream:
        raw = stream.read(maximum + 1)
    require(len(raw) <= maximum, "bounded native metadata")
    return raw

def regular(path, maximum):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= maximum, "regular bounded original native record")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_uid", "st_gid", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, k) == getattr(after, k) for k in fields)
            and len(raw) == before.st_size, "native record changed while read")
    return raw, {"path": str(path), "bytes": len(raw), "sha256": sha(raw),
                 "device": before.st_dev, "inode": before.st_ino, "uid": before.st_uid,
                 "gid": before.st_gid, "mode": stat.S_IMODE(before.st_mode),
                 "mtime_ns": before.st_mtime_ns, "ctime_ns": before.st_ctime_ns}

def membership(raw):
    rows = raw.decode("ascii").splitlines()
    require(len(rows) == 1 and rows[0].startswith("0::/"), "one unified actual cgroup membership")
    value = rows[0][3:]
    require(".." not in Path(value).parts and "\\" not in value, "canonical cgroup path")
    m = JOB_PATTERN.fullmatch(Path(value).name)
    require(m is not None, "actual original systemd service membership")
    return value, m.group(1), Path(value).name.removesuffix(".service")

def cpu_quota(raw):
    words = raw.decode("ascii").split()
    require(len(words) == 2 and all(w.isdigit() for w in words), "finite CPU quota and period")
    quota, period = map(int, words)
    require(quota > 0 and period > 0, "positive CPU quota and period")
    return {"quota_microseconds": quota, "period_microseconds": period}

def mount_contract(raw):
    matches = []
    for line in raw.decode("utf-8").splitlines():
        left, sep, right = line.partition(" - ")
        require(bool(sep), "mountinfo separator")
        a, b = left.split(), right.split()
        if b and b[0] == "cgroup2" and len(a) >= 6 and a[4] == str(CGROUP_ROOT):
            matches.append((a, b))
    require(len(matches) == 1 and matches[0][0][3] == "/",
            "one host-root cgroup2 mount at the pinned path")
    return {"mount_root": "/", "mount_point": str(CGROUP_ROOT), "filesystem": "cgroup2"}

def expected_args(expected, closure_sha, index):
    require(type(index) is int and 0 <= index < 16, "fixed final chunk index")
    require(expected["cohort_index"] == 2 and expected["native_task_count"] == 1,
            "one original native request for the declared separate cohort")
    return list(expected["argv_prefix"]) + ["--closure-sha256", closure_sha]

def capture(expected, argv, phase):
    require(phase in ("driver_before_science", "worker_before_worlds", "worker_after_worlds", "driver_after_science"),
            "explicit kernel snapshot phase")
    started = time.monotonic()
    cg_raw = bounded("/proc/self/cgroup", 16384)
    cg_path, job_id, unit = membership(cg_raw)
    mount_raw = bounded("/proc/self/mountinfo", 1048576)
    mount = mount_contract(mount_raw)
    target = CGROUP_ROOT / cg_path.lstrip("/")
    require(target.resolve() == target, "cgroup directory canonical target")
    cpu_raw = bounded(target / "cpu.max", 1024)
    memory_raw = bounded(target / "memory.max", 1024)
    quota = cpu_quota(cpu_raw)
    require(quota["quota_microseconds"] * 100
            == expected["cpu_quota_percent"] * quota["period_microseconds"],
            "actual CPU cgroup quota matches frozen request")
    memory_text = memory_raw.decode("ascii").strip()
    require(memory_text.isdigit() and int(memory_text) == expected["memory_max_bytes"],
            "actual memory cgroup maximum matches frozen request")
    job_dir = JOB_ROOT / job_id
    req_raw, req_meta = regular(job_dir / "request.json", 65536)
    request = parse(req_raw)
    require(request["job_id"] == job_id and request["unit"] == unit
            and request["job_dir"] == str(job_dir), "request and actual cgroup original identity")
    require(request["executable"] == expected["executable"] and request["args"] == argv,
            "original requested command is the frozen driver")
    for key in ("cpu_quota_percent", "memory_max_bytes", "timeout_seconds", "env",
                "execution_mode", "platform"):
        require(request[key] == expected[key], "original native request contract: " + key)
    require(request["terminal_publication_protocol"] == 1, "durable terminal protocol")
    digest, nonce = request["request_digest"], request["launch_nonce"]
    require(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest)
            and type(nonce) is str and re.fullmatch("[0-9a-f]{32}", nonce),
            "request digest and supervisor nonce")
    require(request["request_fingerprint"] == digest, "native string fingerprint, not legacy displayed u64")
    # The driver can start just before its original launcher atomically publishes launch.json.
    # Read only that same file for at most five seconds. No second start or alternative identity.
    wait_deadline = started + 5.0
    while True:
        try:
            launch_raw, launch_meta = regular(job_dir / "launch.json", 65536)
            break
        except FileNotFoundError:
            if time.monotonic() >= wait_deadline:
                raise
            time.sleep(min(0.05, max(0.0, wait_deadline - time.monotonic())))
    launch = parse(launch_raw)
    require(launch == {"backend": "systemd", "launcher_pid": None, "unit": unit},
            "original persisted launch record; ACK-only ok field is absent here")
    require(bounded("/proc/self/cgroup", 16384) == cg_raw
            and bounded(target / "cpu.max", 1024) == cpu_raw
            and bounded(target / "memory.max", 1024) == memory_raw,
            "cgroup membership and limits stable during capture")
    boot_id = bounded("/proc/sys/kernel/random/boot_id", 128).decode("ascii").strip()
    require(re.fullmatch("[0-9a-f-]{36}", boot_id), "kernel boot identity")
    return {"schema": "hepta.babyai.final.kernel_binding.v1", "phase": phase,
            "captured_before_first_model_or_world": phase in ("driver_before_science", "worker_before_worlds"),
            "pid": os.getpid(), "ppid": os.getppid(), "boot_id": boot_id,
            "job_id": job_id, "unit": unit, "cgroup_path": cg_path,
            "mount": mount, "mountinfo_sha256": sha(mount_raw),
            "proc_cgroup_text": cg_raw.decode("ascii"),
            "cpu_max_text": cpu_raw.decode("ascii"), "cpu_quota": quota,
            "memory_max_text": memory_raw.decode("ascii"), "memory_max_bytes": int(memory_text),
            "request_digest": digest, "launch_nonce": nonce,
            "request_pin": {"bytes": len(req_raw), "sha256": sha(req_raw)},
            "launch_pin": {"bytes": len(launch_raw), "sha256": sha(launch_raw)},
            "request_metadata": req_meta, "launch_metadata": launch_meta,
            "request": request, "launch": launch,
            "request_raw_utf8": req_raw.decode("utf-8"), "launch_raw_utf8": launch_raw.decode("utf-8"),
            "monotonic_seconds": time.monotonic(), "capture_wall_seconds": time.monotonic() - started,
            "no_job_start_or_limit_mutation_by_capture": True}

def same_binding(before, after):
    for field in STABLE_FIELDS:
        require(before[field] == after[field], "kernel original binding changed: " + field)
    require(before["monotonic_seconds"] <= after["monotonic_seconds"], "kernel snapshot order")
    return True
