"""Admit one task-owned, bounded ROG feature extraction and exec in place."""
import argparse
import fcntl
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

MEMORY = 8 * 1024**3
WALL = 900
LIMITS = {
    "RLIMIT_AS": (MEMORY, MEMORY),
    "RLIMIT_CPU": (900, 910),
    "RLIMIT_FSIZE": (64 * 1024**2, 64 * 1024**2),
    "RLIMIT_NOFILE": (128, 128),
    "RLIMIT_CORE": (0, 0),
}
OFFLINE = {
    "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "USE_TF": "0",
    "TOKENIZERS_PARALLELISM": "false", "OMP_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
    "PYTHONDONTWRITEBYTECODE": "1",
}


def require(value, label):
    if not value:
        raise RuntimeError(label)


def ordinary(path, *, directory=False, absent=False):
    p = Path(path)
    require(p.is_absolute() and ".." not in p.parts, "absolute ordinary path")
    for ancestor in reversed(p.parents):
        observed = ancestor.lstat()
        require(stat.S_ISDIR(observed.st_mode), "no symlink parent")
    if absent and not p.exists():
        require(not p.is_symlink(), "absent non-symlink path")
        return p
    observed = p.lstat()
    require(stat.S_ISDIR(observed.st_mode) if directory else
            stat.S_ISREG(observed.st_mode) and observed.st_nlink == 1,
            "ordinary non-symlink target")
    require(observed.st_uid == os.getuid(), "task-owned target")
    return p


def digest(path):
    p = ordinary(path)
    before = p.stat()
    data = p.read_bytes()
    after = p.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
             before.st_ctime_ns) == (after.st_dev, after.st_ino, after.st_size,
                                    after.st_mtime_ns, after.st_ctime_ns),
            "stable source read")
    return hashlib.sha256(data).hexdigest()


def proc_starttime():
    raw = Path("/proc/self/stat").read_text()
    require(len(raw) < 65536, "bounded proc stat")
    return int(raw[raw.rfind(")") + 2:].split()[19])


def actual_cgroup():
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    unified = [s[3:] for s in lines if s.startswith("0::")]
    require(len(unified) == 1 and unified[0].startswith("/") and
            ".." not in Path(unified[0]).parts, "unified cgroup path")
    p = Path("/sys/fs/cgroup") / unified[0].lstrip("/")
    memory_max = (p / "memory.max").read_text().strip()
    cpu_max = (p / "cpu.max").read_text().strip().split()
    require(memory_max == str(MEMORY), "actual H aggregate memory cap")
    require(len(cpu_max) == 2 and cpu_max[0].isdigit() and
            cpu_max[1].isdigit() and int(cpu_max[0]) == int(cpu_max[1]) > 0,
            "actual H aggregate one-CPU quota")
    return {"relative_path": unified[0], "memory_max_bytes": int(memory_max),
            "cpu_max_quota": int(cpu_max[0]), "cpu_max_period": int(cpu_max[1])}


def host_observation():
    raw = Path("/proc/meminfo").read_text()
    require(len(raw) <= 65536, "bounded memory metadata")
    values = {}
    for line in raw.splitlines():
        words = line.split()
        if words and words[0] in {"MemAvailable:", "MemTotal:"}:
            require(len(words) == 3 and words[2] == "kB", "Linux memory units")
            values[words[0][:-1]] = int(words[1]) * 1024
    require(set(values) == {"MemAvailable", "MemTotal"}, "memory observation")
    require(values["MemAvailable"] >= MEMORY, "MemAvailable below 8 GiB")
    pressure = Path("/proc/pressure/memory").read_text()
    require(len(pressure) <= 65536, "bounded memory pressure")
    return values, pressure


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extractor", required=True)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    plan_path = ordinary(args.plan)
    require(plan_path.stat().st_size <= 131072, "bounded plan")
    plan = json.loads(plan_path.read_text())
    require(plan.get("schema") == "pft.row-feature-extraction-plan.v1", "plan schema")
    execution = plan["execution"]
    require(execution["wall_limit_seconds"] == WALL, "fixed science wall 900")
    receipt_id = execution["admission_receipt_id"]
    require(isinstance(receipt_id, str) and
            re.fullmatch(r"[A-Za-z0-9_.-]{1,160}", receipt_id), "receipt identity")
    contract = execution["admission_contract"]
    require(set(contract) == {"task_root", "wrapper_path", "wrapper_sha256",
                              "verifier_sha256", "receipt_path", "lock_path"},
            "exact admission contract")
    root = ordinary(contract["task_root"], directory=True)
    wrapper = ordinary(__file__)
    extractor = ordinary(args.extractor)
    verifier = ordinary(extractor.parent / "verify_admission.py")
    require(str(wrapper) == contract["wrapper_path"], "frozen wrapper path")
    require(digest(wrapper) == contract["wrapper_sha256"], "frozen wrapper SHA256")
    require(digest(verifier) == contract["verifier_sha256"], "frozen verifier SHA256")
    require(digest(extractor) == execution["extractor_sha256"], "frozen extractor SHA256")
    for p in (wrapper, extractor, verifier, plan_path):
        require(p.is_relative_to(root), "source inside task root")
    output = ordinary(args.output, absent=True)
    require(output.is_relative_to(root) and not output.exists(), "new task output")
    receipt_path = ordinary(contract["receipt_path"], absent=True)
    lock_path = ordinary(contract["lock_path"], absent=True)
    require(receipt_path.is_relative_to(root) and not receipt_path.exists(),
            "new task admission receipt")
    require(lock_path.is_relative_to(root), "task-local mutex path")
    require(output != receipt_path and output != lock_path and
            receipt_path != lock_path, "separate task paths")
    expected_python = root / "runtime/bin/python"
    require(Path(sys.executable) == expected_python, "task Python executable")
    require(Path(sys.prefix) == root / "runtime", "task Python prefix")
    for name in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "PYTHONPATH", "PYTHONHOME"):
        require(not os.environ.get(name), "unexpected injection environment " + name)
    for name, value in OFFLINE.items():
        require(os.environ.get(name) == value, "fixed offline environment " + name)
    cgroup = actual_cgroup()
    require(os.getpriority(os.PRIO_PROCESS, 0) == 15, "actual H nice 15")
    affinity = sorted(os.sched_getaffinity(0))
    require(bool(affinity), "available CPU affinity")
    os.sched_setaffinity(0, {affinity[0]})
    require(len(os.sched_getaffinity(0)) == 1, "one-core affinity")
    for name, values in LIMITS.items():
        resource.setrlimit(getattr(resource, name), values)
        require(resource.getrlimit(getattr(resource, name)) == values,
                "actual " + name)
    memory, pressure = host_observation()
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    observed = os.fstat(fd)
    require(stat.S_ISREG(observed.st_mode) and observed.st_nlink == 1 and
            observed.st_uid == os.getuid() and observed.st_size == 0 and
            stat.S_IMODE(observed.st_mode) == 0o600, "ordinary empty task mutex")
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    os.set_inheritable(fd, True)
    current = lock_path.lstat()
    require((observed.st_dev, observed.st_ino) == (current.st_dev, current.st_ino),
            "same locked task inode")
    issued = time.monotonic_ns()
    receipt = {
        "schema": "pft.rog-extraction-admission.v1", "status": "ADMITTED",
        "receipt_id": receipt_id, "pid": os.getpid(), "uid": os.getuid(),
        "proc_starttime_ticks": proc_starttime(), "python_executable": sys.executable,
        "wrapper_sha256": digest(wrapper), "extractor_sha256": digest(extractor),
        "verifier_sha256": digest(verifier), "plan_sha256": digest(plan_path),
        "task_root": str(root), "issued_monotonic_ns": issued,
        "deadline_monotonic_ns": issued + WALL * 1_000_000_000,
        "wall_limit_seconds": WALL, "cgroup": cgroup,
        "resource_limits": {k: list(resource.getrlimit(getattr(resource, k)))
                            for k in LIMITS},
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0), "host_memory": memory,
        "host_memory_pressure": pressure,
        "lock": {"path": str(lock_path), "fd": fd, "dev": observed.st_dev,
                 "ino": observed.st_ino, "mode": stat.S_IMODE(observed.st_mode),
                 "size": observed.st_size, "nlink": observed.st_nlink,
                 "uid": observed.st_uid},
        "scope": "only this task-local offline CPU event",
        "production_guard_or_priority_authority": False,
    }
    data = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    with receipt_path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    receipt_path.chmod(0o400)
    env = os.environ.copy()
    env["PFT_ADMISSION_RECEIPT_PATH"] = str(receipt_path)
    env["PFT_ADMISSION_RECEIPT_SHA256"] = hashlib.sha256(data).hexdigest()
    remaining = (receipt["deadline_monotonic_ns"] - time.monotonic_ns()) / 1e9
    require(0 < remaining <= WALL, "positive remaining science deadline")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    print(json.dumps({"schema": receipt["schema"], "status": "ADMITTED",
                      "receipt_id": receipt_id, "pid": os.getpid(),
                      "receipt_sha256": env["PFT_ADMISSION_RECEIPT_SHA256"]}), flush=True)
    os.execve(sys.executable, [sys.executable, "-I", "-B", str(extractor),
                              "--plan", str(plan_path), "--output", str(output)], env)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"schema": "pft.rog-extraction-admission.v1",
                          "status": "REJECTED", "science_executed": False,
                          "error": type(exc).__name__ + ": " + str(exc)}),
              file=sys.stderr, flush=True)
        raise
