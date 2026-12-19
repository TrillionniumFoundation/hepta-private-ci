"""Bounded ordinary preparation; no scientific code or model import."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
MIB = 1024 ** 2
LOG_CAP = 2 * MIB
DISK_CAP = 4 * 1024 ** 3


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, expected=None, cap=2 * MIB):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > cap:
        raise ValueError("Expected bounded ordinary input: " + str(path))
    raw = path.read_bytes()
    if len(raw) != info.st_size or (expected and identity(raw)["sha256"] != expected):
        raise ValueError("Input identity: " + str(path))
    return raw


def new_bytes(path, raw, cap=2 * MIB):
    if len(raw) > cap:
        raise ValueError("Publication cap: " + str(path))
    with Path(path).open("xb") as handle:
        handle.write(raw)


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def directory(path, create=False):
    path = Path(path)
    if create:
        path.mkdir(mode=0o700, parents=False, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or path.resolve() != path:
        raise ValueError("Ordinary owned directory required: " + str(path))
    return path


def host(memory_max):
    if os.name != "posix" or not Path("/proc/self/cgroup").is_file():
        raise RuntimeError("This preparation profile requires Linux")
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    if len(os.sched_getaffinity(0)) != 1:
        raise RuntimeError("Single CPU affinity")
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    if os.getpriority(os.PRIO_PROCESS, 0) != 15:
        raise RuntimeError("Observed nice must equal 15")
    raw = Path("/proc/self/cgroup").read_text()
    rel = [line.split(":", 2)[2] for line in raw.splitlines() if line.startswith("0::")]
    if len(rel) != 1 or ".." in Path(rel[0]).parts:
        raise RuntimeError("Unified cgroup location")
    cg = Path("/sys/fs/cgroup") / rel[0].lstrip("/")
    memory = (cg / "memory.max").read_text().strip()
    cpu = (cg / "cpu.max").read_text().split()
    if not memory.isdigit() or not 0 < int(memory) <= memory_max:
        raise RuntimeError("Normal supervisor must supply the declared MemoryMax")
    if len(cpu) != 2 or not all(v.isdigit() for v in cpu) or not 0 < int(cpu[0]) <= int(cpu[1]):
        raise RuntimeError("Normal supervisor must supply at most one CPU quota")
    return {"affinity": sorted(os.sched_getaffinity(0)), "nice": 15, "cgroup": raw,
            "memory_max": memory, "cpu_max": cpu,
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "address_space_limit_modified": False}


def public_environment(tmp, cache):
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "PIP_CONFIG_FILE": os.devnull, "NETRC": os.devnull,
            "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INPUT": "1",
            "PIP_KEYRING_PROVIDER": "disabled", "TMPDIR": str(tmp),
            "XDG_CACHE_HOME": str(cache), "CUDA_VISIBLE_DEVICES": "",
            "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}


def tree_bytes(paths):
    total = count = 0
    for root in paths:
        for base, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [d for d in dirs if not (Path(base) / d).is_symlink()]
            for name in files:
                info = (Path(base) / name).lstat()
                count += 1
                if count > 100000:
                    raise RuntimeError("Preparation file-count bound")
                if stat.S_ISREG(info.st_mode):
                    total += info.st_size
    return total


def alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False


def command(argv, label, folder, env, deadline, monitored, records):
    out, err = folder / (label + ".stdout.txt"), folder / (label + ".stderr.txt")
    row = {"argv": argv, "label": label, "started": False, "group_absent": False}
    records.append(row)
    begin = time.monotonic()
    with out.open("xb") as stdout, err.open("xb") as stderr:
        if begin >= deadline:
            raise TimeoutError("Preparation deadline before command")
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 cwd=folder, env=env, start_new_session=True)
        row.update(started=True, pid=child.pid)
        failure = None
        next_disk = begin
        try:
            while child.poll() is None:
                now = time.monotonic()
                if now >= deadline:
                    raise TimeoutError("Preparation command deadline")
                if max(os.fstat(stdout.fileno()).st_size, os.fstat(stderr.fileno()).st_size) > LOG_CAP:
                    raise RuntimeError("Preparation log cap")
                if now >= next_disk:
                    used = tree_bytes(monitored)
                    row["observed_task_bytes"] = used
                    if used > DISK_CAP:
                        raise RuntimeError("Preparation observed disk cap")
                    next_disk = now + 0.5
                time.sleep(min(0.05, max(0.0, deadline - now)))
        except BaseException as exc:
            failure = exc
        finally:
            cleanup_started = time.monotonic()
            cleanup_end = cleanup_started + 2.0
            if alive(child.pid):
                failure = failure or RuntimeError("Owned process group survived its leader")
                os.killpg(child.pid, signal.SIGKILL)
            try:
                child.wait(timeout=max(0.001, cleanup_end - time.monotonic()))
            except subprocess.TimeoutExpired:
                failure = failure or RuntimeError("Owned leader reap deadline")
            while alive(child.pid) and time.monotonic() < cleanup_end:
                time.sleep(min(0.02, max(0.0, cleanup_end - time.monotonic())))
            row["group_absent"] = not alive(child.pid)
            row["cleanup_seconds"] = time.monotonic() - cleanup_started
            row["cleanup_deadline_met"] = row["cleanup_seconds"] <= 2.0
            if not row["cleanup_deadline_met"]:
                failure = failure or RuntimeError("Observed cleanup exceeded two seconds")
            row.update(returncode=child.returncode, elapsed_seconds=time.monotonic() - begin,
                       stdout_bytes=os.fstat(stdout.fileno()).st_size,
                       stderr_bytes=os.fstat(stderr.fileno()).st_size)
            if not row["group_absent"] or max(row["stdout_bytes"], row["stderr_bytes"]) > LOG_CAP:
                failure = failure or RuntimeError("Final process group or log bound")
        if failure:
            raise failure
        if child.returncode != 0 or time.monotonic() > deadline:
            raise RuntimeError("Command failed or observed after deadline: " + label)


def finish(folder, report, start, deadline):
    report["elapsed_seconds"] = time.monotonic() - start
    report["process_cpu_seconds"] = time.process_time()
    report["parent_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    report["complete"] = bool(report.get("complete")) and time.monotonic() <= deadline
    path = folder / "receipt.json"
    monitored = [ROOT / "dependencies_plan", ROOT / "dependencies_install", ROOT / "venv"]
    raw = json_bytes(report)
    if tree_bytes(monitored) + len(raw) > DISK_CAP:
        report.update(complete=False, final_publication_disk_cap_exceeded=True)
        raw = json_bytes(report)
    new_bytes(path, raw, cap=512 * 1024)
    if tree_bytes(monitored) > DISK_CAP:
        report.update(complete=False, final_publication_disk_cap_exceeded=True)
        path.write_bytes(json_bytes(report))
    print(json.dumps({"complete": report["complete"], "receipt": str(path),
                      "receipt_identity": identity(read(path))}, allow_nan=False), flush=True)
    if time.monotonic() > deadline:
        report.update(complete=False, late_publication=True)
        raw = json_bytes(report)
        if len(raw) > 512 * 1024:
            raise RuntimeError("Failure receipt cap")
        path.write_bytes(raw)
    return 0 if report["complete"] else 4
