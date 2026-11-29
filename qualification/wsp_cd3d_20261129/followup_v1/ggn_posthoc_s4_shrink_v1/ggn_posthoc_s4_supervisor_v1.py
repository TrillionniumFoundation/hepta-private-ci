#!/usr/bin/env python3
"""Exclusive one-child supervisor; does not import a numerical package."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

WORKER_SHA = "8be7c6504d224f57f8b19f7866ec44da3745a135f304155fb2d8430577e46b03"
PROTOCOL_SHA = "8b300578a0bd2b0ec75fa9e1a8a251abad3f98d26f2b1f73065be6bc25b0bb1c"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
PYTHON_BYTES = 7477160
WORKER = "ggn_posthoc_s4_shrink_v1.py"
PROTOCOL = "GGN_POSTHOC_S4_SHRINK_PROTOCOL_V1.json"
ROOT = Path("/home/qq/.local/share/hepta-research/ggn-posthoc-s4-shrink-20261129-v1")
OUT = ROOT / "result"
VENV_PYTHON = "/home/qq/.venvs/rocm10/bin/python"
AS_BYTES = 16 * 1024 ** 3
RSS_BYTES = 2 * 1024 ** 3
FILE_BYTES = 16 * 1024 ** 2
CHILD_CPU_SECONDS = 60
CHILD_WALL_SECONDS = 90
SUPERVISOR_SECONDS = 100


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def file_sha(path):
    h = hashlib.sha256()
    count = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        require(stat.S_ISREG(a.st_mode), "regular source required")
        while True:
            part = os.read(fd, 1024 * 1024)
            if not part:
                break
            count += len(part)
            h.update(part)
        b = os.fstat(fd)
        ident = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(ident(a) == ident(b), "source changed")
        return {"bytes": count, "sha256": h.hexdigest(), "device": a.st_dev,
                "inode": a.st_ino, "nlink": a.st_nlink}
    finally:
        os.close(fd)


def create(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return {"name": path.name, "bytes": len(data), "sha256": digest(data)}


def before_exec():
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    resource.setrlimit(resource.RLIMIT_CPU, (CHILD_CPU_SECONDS, CHILD_CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def supervisor_cpu_limit(signum, frame):
    raise TimeoutError("supervisor CPU soft limit")


def main():
    began = time.perf_counter()
    cpu_began = time.process_time()
    require(sys.version.split()[0] == "3.14.4", "supervisor Python version differs")
    require(Path(__file__).resolve().parent == ROOT, "unexpected prepared source directory")
    require(not ROOT.is_symlink() and ROOT.is_dir(), "source directory identity")
    own = file_sha(Path(__file__))
    executable = file_sha(Path(sys.executable).resolve())
    require(executable["bytes"] == PYTHON_BYTES and executable["sha256"] == PYTHON_SHA,
            "supervisor interpreter differs")
    require(Path(VENV_PYTHON).resolve() == Path("/usr/bin/python3.14"),
            "venv interpreter target differs")
    sources = {"worker": file_sha(ROOT / WORKER), "protocol": file_sha(ROOT / PROTOCOL)}
    require(sources["worker"]["sha256"] == WORKER_SHA, "worker identity differs")
    require(sources["protocol"]["sha256"] == PROTOCOL_SHA, "protocol identity differs")
    protocol = json.loads((ROOT / PROTOCOL).read_bytes())
    budget = protocol["finite_budget"]
    require(budget["worker_wall_seconds"] == CHILD_WALL_SECONDS
            and budget["worker_cpu_seconds"] == CHILD_CPU_SECONDS
            and budget["worker_address_space_bytes"] == AS_BYTES
            and budget["worker_resident_bytes_supervised_max"] == RSS_BYTES
            and budget["supervisor_active_wall_seconds"] == SUPERVISOR_SECONDS,
            "supervisor/protocol budget differs")
    require(time.perf_counter() - began < 10, "source preflight consumed launch reserve")
    # Creating this unique output directory is itself an irreversible attempt claim:
    # any pre-existing directory means reconcile it, never start another child.
    OUT.mkdir(mode=0o700, exist_ok=False)
    claim = create(OUT / "CONTROL_INTENT.json", dump({
        "schema": "hepta.ggn.posthoc-s4-shrink-intent.v1",
        "worker_sha256": WORKER_SHA, "protocol_sha256": PROTOCOL_SHA,
        "runner": own, "interpreter": executable, "source_pins": sources,
        "idempotency_key": "wsp-ggn-posthoc-s4-shrink-20261129-v1",
        "child_budget": 1, "automatic_retry": False,
        "maximum_head_calls": 11, "new_encoder_forwards": 0,
        "preexisting_directory_refuses_launch": True}))
    stdout_path = OUT / "STDOUT.txt"
    stderr_path = OUT / "STDERR.txt"
    environment = {
        "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "CUDA_VISIBLE_DEVICES": "", "HIP_VISIBLE_DEVICES": "", "ROCR_VISIBLE_DEVICES": ""}
    command = [VENV_PYTHON, "-I", "-B", str(ROOT / WORKER), "--protocol",
               str(ROOT / PROTOCOL), "--protocol-sha256", PROTOCOL_SHA, "--out", str(OUT)]
    child = None
    error = None
    kill_reason = None
    killed = False
    reaped = False
    observed_rss_bytes = 0
    observed_process_threads = 0
    worker_started = None
    child_finished = None
    launch_wall = None
    result_status = None
    # Soft parent limits remain raisable in the sole child before exec.
    resource.setrlimit(resource.RLIMIT_CPU, (10, CHILD_CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 ** 2, AS_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGXCPU, supervisor_cpu_limit)
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        try:
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr, cwd=ROOT,
                                     env=environment, start_new_session=True,
                                     preexec_fn=before_exec, close_fds=True)
            worker_started = time.perf_counter()
            launch_wall = worker_started - began
            deadline = min(worker_started + CHILD_WALL_SECONDS,
                           began + SUPERVISOR_SECONDS - 5)
            create(OUT / "LAUNCH_RECEIPT.json", dump({
                "pid": child.pid, "owned_process_group": child.pid,
                "command": command, "environment": environment,
                "worker_wall_allowance_seconds": deadline - worker_started,
                "launch_after_supervisor_seconds": launch_wall, "claim": claim,
                "new_scientific_children": 1}))
            while child.poll() is None:
                if time.perf_counter() >= deadline:
                    kill_reason = "EXTERNAL_WORKER_WALL_DEADLINE"
                    break
                try:
                    status = Path("/proc/%d/status" % child.pid).read_text()
                    for line in status.splitlines():
                        if line.startswith("VmRSS:"):
                            rss = int(line.split()[1]) * 1024
                            observed_rss_bytes = max(observed_rss_bytes, rss)
                            if rss > RSS_BYTES:
                                kill_reason = "WORKER_RSS_BOUND"
                        if line.startswith("Threads:"):
                            observed_process_threads = max(observed_process_threads, int(line.split()[1]))
                except FileNotFoundError:
                    pass
                if kill_reason:
                    break
                time.sleep(.02)
        except BaseException:
            error = traceback.format_exc()
        finally:
            if child is not None:
                if child.poll() is None:
                    if kill_reason is None:
                        kill_reason = "SUPERVISOR_EXCEPTION"
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                        killed = True
                    except ProcessLookupError:
                        pass
                try:
                    child.wait(timeout=5)
                    reaped = True
                    child_finished = time.perf_counter()
                except BaseException:
                    error = (error or "") + traceback.format_exc()
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    if error:
        create(OUT / "SUPERVISOR_EXCEPTION.txt", error.encode())
    scientific_result = None
    if (OUT / "RESULT.json").is_file():
        scientific_result = file_sha(OUT / "RESULT.json")
        result_status = json.loads((OUT / "RESULT.json").read_bytes()).get("status")
    receipt = {
        "schema": "hepta.ggn.posthoc-s4-shrink-process.v1",
        "protocol_sha256": PROTOCOL_SHA, "worker_sha256": WORKER_SHA,
        "runner": own, "interpreter": executable, "intent": claim,
        "pid": child.pid if child else None, "child_launched": child is not None,
        "exit_code": child.returncode if child else None, "reaped": reaped,
        "owned_child_killed": killed, "kill_reason": kill_reason,
        "supervisor_exception": error is not None,
        "child_external_wall_seconds": child_finished - worker_started
            if child_finished is not None and worker_started is not None else None,
        "supervisor_active_wall_seconds": time.perf_counter() - began,
        "supervisor_cpu_seconds": time.process_time() - cpu_began,
        "child_user_cpu_seconds": usage_after.ru_utime - usage_before.ru_utime,
        "child_system_cpu_seconds": usage_after.ru_stime - usage_before.ru_stime,
        "sampled_child_peak_rss_bytes": observed_rss_bytes,
        "children_ru_maxrss_kib": usage_after.ru_maxrss,
        "rss_budget_exceeded": bool(observed_rss_bytes > RSS_BYTES
                                    or usage_after.ru_maxrss * 1024 > RSS_BYTES),
        "sampled_child_max_resident_threads": observed_process_threads,
        "stdout": file_sha(stdout_path), "stderr": file_sha(stderr_path),
        "scientific_result": scientific_result, "scientific_result_status": result_status,
        "completed_process": bool(child is not None and child.returncode == 0
                                  and reaped and not killed and not error
                                  and scientific_result is not None
                                  and observed_rss_bytes <= RSS_BYTES
                                  and usage_after.ru_maxrss * 1024 <= RSS_BYTES
                                  and child_finished - worker_started <= CHILD_WALL_SECONDS
                                  and time.perf_counter() - began <= SUPERVISOR_SECONDS),
        "receipt_archival_after_child_reap_excluded_from_scientific_clock": True,
        "automatic_retry": False}
    process = create(OUT / "PROCESS.json", dump(receipt))
    print(json.dumps({"process": process, "receipt": receipt}, sort_keys=True), flush=True)
    require(receipt["completed_process"], "one-shot process failed; retain and reconcile, do not retry")


if __name__ == "__main__":
    main()
