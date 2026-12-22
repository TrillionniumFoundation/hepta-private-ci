#!/usr/bin/env python3
"""Create-only launcher for the reviewed saved-design experiment; never auto-retries."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "execution-v2"
EXPERIMENT_ID = "hepta-p15-saved-collocation-d01ae8c518bc-recovery-v2"
THREAD_KEYS = (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
)
CPU_SOFT = 180
CPU_HARD = 181
CORE_WALL = 240
OUTER_ALARM = 265
ADDRESS_SPACE = 2*1024**3
OUTPUT_BUDGET = 32*1024**2
MIN_FREE = 256*1024**2


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")


def alarm(signum, frame):
    raise TimeoutError("frozen outer 265-second alarm")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute-frozen-once", required=True, action="store_true")
    parser.parse_args()
    started = time.perf_counter()
    cpu_started = time.process_time()
    if OUTPUT.exists():
        raise SystemExit("execution-v1 already exists; refusing to rerun or overwrite")
    free = shutil.disk_usage(HERE).free
    if free < MIN_FREE:
        raise SystemExit(f"free space {free} is below frozen minimum {MIN_FREE}")
    freeze_data = (HERE / "FREEZE.json").read_bytes()
    frozen = json.loads(freeze_data)
    for entry in frozen["files"]:
        path = HERE / entry["path"]
        data = path.read_bytes()
        if path.is_symlink() or len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
            raise SystemExit("implementation freeze failed: " + str(path))
    for entry in frozen["external_inputs"]:
        path = Path(entry["path"])
        data = path.read_bytes()
        if path.is_symlink() or len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
            raise SystemExit("external freeze failed: " + str(path))
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise SystemExit("no allowed CPU")
    cpu = allowed[0]
    environment = os.environ.copy()
    environment.update({key: "1" for key in THREAD_KEYS})
    environment["PYTHONHASHSEED"] = "0"
    environment["PYTHONUNBUFFERED"] = "1"
    command = [sys.executable, str(HERE / "p15_saved_collocation_v1.py"),
               "--execute-frozen-once"]
    OUTPUT.mkdir()
    write_json(OUTPUT / "LAUNCH_START.json", {
        "experiment_id": EXPERIMENT_ID, "unix_time": time.time(), "launcher_pid": os.getpid(),
        "command": command, "cwd": str(HERE), "freeze_sha256": sha(freeze_data),
        "python_version": platform.python_version(), "platform": platform.platform(),
        "free_bytes_before": free, "required_free_bytes": MIN_FREE,
        "parent_allowed_cpus": allowed, "child_cpu_affinity": [cpu],
        "thread_environment": {key: environment[key] for key in THREAD_KEYS},
        "pythonhashseed": "0", "core_cpu_soft_seconds": CPU_SOFT,
        "core_cpu_hard_seconds": CPU_HARD, "core_wall_timeout_seconds": CORE_WALL,
        "outer_alarm_seconds": OUTER_ALARM, "child_rlimit_as_bytes": ADDRESS_SPACE,
        "output_budget_postcheck_bytes": OUTPUT_BUDGET,
        "native_forward_planned": 0, "scientific_cloud_requests_planned": 0,
        "automatic_retry": False,
    })

    def limits():
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_SOFT, CPU_HARD))
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    child = None
    reason = None
    failure_traceback = None
    returncode = None
    child_start = None
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, OUTER_ALARM)
    try:
        with (OUTPUT / "stdout.log").open("xb") as stdout, \
             (OUTPUT / "stderr.log").open("xb") as stderr:
            child_start = time.perf_counter()
            child = subprocess.Popen(command, cwd=HERE, env=environment,
                                     stdout=stdout, stderr=stderr, preexec_fn=limits,
                                     start_new_session=True)
            returncode = child.wait(timeout=CORE_WALL)
    except BaseException as error:
        reason = type(error).__name__ + ": " + str(error)
        failure_traceback = traceback.format_exc()
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=3)
            returncode = child.returncode
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    if child is not None and child.poll() is None:
        raise RuntimeError("unknown child lifecycle; no retries permitted")
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    output_bytes = sum(p.stat().st_size for p in OUTPUT.rglob("*") if p.is_file())
    report_exists = (OUTPUT / "REPORT.json").is_file()
    execution_complete = returncode == 0 and reason is None and report_exists
    result = {
        "experiment_id": EXPERIMENT_ID, "child_pid": child.pid if child else None,
        "child_exit_code": returncode, "launch_or_timeout_error": reason,
        "failure_traceback": failure_traceback, "automatic_retry": False,
        "launcher_wall_seconds": time.perf_counter()-started,
        "launcher_own_cpu_seconds": time.process_time()-cpu_started,
        "child_wall_seconds": time.perf_counter()-child_start if child_start else None,
        "child_user_cpu_seconds": usage.ru_utime, "child_system_cpu_seconds": usage.ru_stime,
        "child_maxrss_kib_linux": usage.ru_maxrss,
        "output_bytes_before_this_receipt": output_bytes,
        "output_budget_bytes": OUTPUT_BUDGET, "report_saved": report_exists,
        "complete": False,
        "limits_scope": "CPU/AS hard OS limits; wall termination has bounded shutdown grace; directory bytes checked after execution",
        "partial_outputs_retained": True, "completed_unix_time": time.time(),
    }
    entries = []
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            entries.append({"path": path.relative_to(OUTPUT).as_posix(),
                            "bytes": len(data), "sha256": sha(data)})
    # Account for both terminal JSON files before publishing either. Their
    # SHA strings have fixed length, so only decimal size fields need a small
    # metadata fixed point. No scientific work is repeated.
    final_bytes = output_bytes
    for _ in range(10):
        result["output_bytes_including_terminal_files"] = final_bytes
        result["complete"] = execution_complete and final_bytes <= OUTPUT_BUDGET
        result_data = (json.dumps(result, ensure_ascii=False, indent=2,
                                  allow_nan=False)+"\n").encode()
        manifest = {
            "file_count": len(entries)+1,
            "files": entries+[{"path": "LAUNCH_RESULT.json", "bytes": len(result_data),
                               "sha256": sha(result_data)}],
            "self_excluded": True, "includes_actual_stdout_stderr_and_exit": True,
        }
        manifest_data = (json.dumps(manifest, ensure_ascii=False, indent=2,
                                    allow_nan=False)+"\n").encode()
        new_size = output_bytes+len(result_data)+len(manifest_data)
        if new_size == final_bytes:
            break
        final_bytes = new_size
    else:
        raise RuntimeError("terminal metadata size did not stabilize")
    with (OUTPUT / "LAUNCH_RESULT.json").open("xb") as handle:
        handle.write(result_data)
    with (OUTPUT / "ALL_OUTPUT_MANIFEST.json").open("xb") as handle:
        handle.write(manifest_data)
    print(json.dumps(result), flush=True)
    raise SystemExit(0 if result["complete"] else 1)


if __name__ == "__main__":
    main()
