"""Check external Linux admission against the process inherited through exec.

This verifier creates neither an admission nor a production lease.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

GIB = 1024**3
LIMITS = {
    "RLIMIT_AS": [8*GIB, 8*GIB], "RLIMIT_CPU": [900, 910],
    "RLIMIT_FSIZE": [64*1024**2, 64*1024**2],
    "RLIMIT_NOFILE": [128, 128], "RLIMIT_CORE": [0, 0],
}


def unique_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("Duplicate admission JSON field")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite admission JSON")))


def bounded_bytes(path, limit):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit or before.st_nlink != 1 or before.st_uid != os.getuid():
            raise ValueError("Admission identity is not a bounded owned regular file")
        raw = stream.read(limit+1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if len(raw) > limit or identity(before) != identity(after):
        raise ValueError("Admission file changed while reading")
    return raw


def process_starttime():
    raw = Path("/proc/self/stat").read_text()
    return int(raw[raw.rfind(")")+2:].split()[19])


def current_cgroup():
    entries = Path("/proc/self/cgroup").read_text().splitlines()
    unified = [entry[3:] for entry in entries if entry.startswith("0::")]
    if len(unified) != 1 or not unified[0].startswith("/") or ".." in Path(unified[0]).parts:
        raise ValueError("One active cgroup v2 membership is required")
    path = Path("/sys/fs/cgroup")/unified[0].lstrip("/")
    memory = (path/"memory.max").read_text().strip()
    cpu = (path/"cpu.max").read_text().split()
    if memory == "max" or len(cpu) != 2 or cpu[0] == "max":
        raise ValueError("Memory and CPU cgroup limits must be active")
    if os.getpid() not in {int(pid) for pid in (path/"cgroup.procs").read_text().split()}:
        raise ValueError("Current PID is absent from its admitted cgroup")
    events = dict(line.split() for line in (path/"cgroup.events").read_text().splitlines())
    if events.get("populated") != "1":
        raise ValueError("Admitted cgroup is not populated")
    return {"relative_path": unified[0], "memory_max_bytes": int(memory),
            "cpu_max_quota": int(cpu[0]), "cpu_max_period": int(cpu[1])}


def verify_lock(expected):
    descriptor = expected["fd"]
    if type(descriptor) is not int or descriptor < 3 or not os.get_inheritable(descriptor):
        raise ValueError("Expected an inherited task lock descriptor")
    actual = os.fstat(descriptor)
    fields = {"dev": actual.st_dev, "ino": actual.st_ino, "mode": stat.S_IMODE(actual.st_mode),
              "size": actual.st_size, "nlink": actual.st_nlink, "uid": actual.st_uid}
    if any(expected.get(key) != value for key, value in fields.items()):
        raise ValueError("Inherited lock inode identity differs")
    if not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1 or actual.st_uid != os.getuid() or actual.st_mode & 0o077:
        raise ValueError("Task lock is not an owned private regular file")
    locks = [line.split() for line in Path(f"/proc/self/fdinfo/{descriptor}").read_text().splitlines() if line.startswith("lock:")]
    expected_inode = (os.major(actual.st_dev), os.minor(actual.st_dev), actual.st_ino)
    inherited = False
    for lock_fields in locks:
        if len(lock_fields) == 9 and lock_fields[2:5] == ["FLOCK", "ADVISORY", "WRITE"] and lock_fields[5] == str(os.getpid()):
            inode = lock_fields[6].split(":")
            if len(inode) == 3 and (int(inode[0], 16), int(inode[1], 16), int(inode[2])) == expected_inode and lock_fields[7:] == ["0", "EOF"]:
                inherited = True
    if not inherited:
        raise ValueError("The inherited descriptor has no existing exclusive task flock")
    competitor = os.open(expected["path"], os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        other = os.fstat(competitor)
        if (other.st_dev, other.st_ino) != (actual.st_dev, actual.st_ino):
            raise ValueError("Task lock path no longer names the inherited inode")
        try:
            fcntl.flock(competitor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return fields
        fcntl.flock(competitor, fcntl.LOCK_UN)
        raise ValueError("Independent lock attempt unexpectedly succeeded")
    finally:
        os.close(competitor)


def verify_external_admission(plan, plan_sha256, extractor_path, output):
    execution = plan["execution"]
    contract = execution["admission_contract"]
    if set(contract) != {"task_root", "wrapper_path", "wrapper_sha256", "verifier_sha256", "receipt_path", "lock_path"}:
        raise ValueError("Admission contract fields differ")
    task_root = Path(contract["task_root"]).resolve(strict=True)
    if not Path(output).resolve(strict=True).is_relative_to(task_root):
        raise ValueError("Scientific output must remain inside the isolated task directory")
    path = Path(os.environ.get("PFT_ADMISSION_RECEIPT_PATH", ""))
    if not path.is_absolute() or path != Path(contract["receipt_path"]) or not path.resolve(strict=True).is_relative_to(task_root):
        raise ValueError("External receipt path differs from the frozen contract")
    raw = bounded_bytes(path, 65536)
    sha = hashlib.sha256(raw).hexdigest()
    if sha != os.environ.get("PFT_ADMISSION_RECEIPT_SHA256"):
        raise ValueError("External receipt hash differs from the wrapper handoff")
    admission = unique_json(raw)
    if admission.get("schema") != "pft.rog-extraction-admission.v1" or admission.get("status") != "ADMITTED":
        raise ValueError("A real external admission is required")
    if not execution["admission_receipt_id"] or admission.get("receipt_id") != execution["admission_receipt_id"]:
        raise ValueError("Admission receipt identifier differs")
    checks = {"pid": os.getpid(), "proc_starttime_ticks": process_starttime(), "uid": os.getuid(),
              "task_root": str(task_root), "plan_sha256": plan_sha256,
              "extractor_sha256": hashlib.sha256(bounded_bytes(extractor_path, 262144)).hexdigest(),
              "verifier_sha256": hashlib.sha256(bounded_bytes(__file__, 262144)).hexdigest(),
              "wrapper_sha256": hashlib.sha256(bounded_bytes(contract["wrapper_path"], 262144)).hexdigest()}
    if any(admission.get(key) != value for key, value in checks.items()):
        raise ValueError("External admission is not bound to this live process and frozen source")
    if checks["extractor_sha256"] != execution["extractor_sha256"] or checks["wrapper_sha256"] != contract["wrapper_sha256"] or checks["verifier_sha256"] != contract["verifier_sha256"]:
        raise ValueError("Admission code differs from the frozen plan")
    if Path(admission["python_executable"]).absolute() != Path(sys.executable).absolute():
        raise ValueError("Admitted Python executable differs")
    if admission.get("wall_limit_seconds") != 900 or execution["wall_limit_seconds"] != 900:
        raise ValueError("Scientific wall contract must be 900 seconds")
    now = time.monotonic_ns()
    issued, deadline = admission["issued_monotonic_ns"], admission["deadline_monotonic_ns"]
    if type(issued) is not int or type(deadline) is not int or deadline-issued != 900*10**9 or not issued <= now < deadline:
        raise ValueError("Admission monotonic deadline is invalid or expired")
    remaining = (deadline-now)/10**9
    timer, interval = signal.getitimer(signal.ITIMER_REAL)
    if not 0 < timer <= remaining+1.0 or interval != 0:
        raise ValueError("The wrapper wall timer did not survive exec")
    actual_limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in LIMITS}
    if actual_limits != LIMITS or admission.get("resource_limits") != LIMITS:
        raise ValueError("Actual process resource limits differ")
    cgroup = current_cgroup()
    if cgroup != admission.get("cgroup") or cgroup["memory_max_bytes"] != 8*GIB or cgroup["cpu_max_quota"] != cgroup["cpu_max_period"] or cgroup["cpu_max_period"] <= 0:
        raise ValueError("Actual 8 GiB / one-core cgroup contract differs")
    affinity, nice = sorted(os.sched_getaffinity(0)), os.getpriority(os.PRIO_PROCESS, 0)
    if len(affinity) != 1 or affinity != admission.get("affinity") or nice != 15 or admission.get("nice") != nice:
        raise ValueError("Actual one-core affinity or nice value differs")
    available = next(int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable:"))
    if admission["host_memory"]["MemAvailable"] < 8*GIB or available < 8*GIB:
        raise ValueError("Live host memory does not meet the admission floor")
    if admission["lock"]["path"] != contract["lock_path"] or not Path(contract["lock_path"]).resolve(strict=True).is_relative_to(task_root):
        raise ValueError("Task lock path differs from the frozen contract")
    lock = verify_lock(admission["lock"])
    return {"receipt_sha256": sha, "receipt_id": admission["receipt_id"], "pid": checks["pid"],
            "proc_starttime_ticks": checks["proc_starttime_ticks"], "remaining_wall_seconds": remaining,
            "deadline_monotonic_ns": deadline, "resource_limits": actual_limits, "cgroup": cgroup,
            "affinity": affinity, "nice": nice, "live_mem_available_bytes": available,
            "inherited_lock": lock, "actual_conditions_verified": True}
