"""Independent one-shot launcher; invoke only after root reviews the frozen source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
FILE_LIMIT = 16 << 20
TOTAL_LIMIT = 64 << 20


def require(ok, text):
    if not ok:
        raise ValueError(text)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(pin):
    path = Path(pin["path"])
    sha, count = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            sha.update(block)
            count += len(block)
    require(count == pin["bytes"] and sha.hexdigest() == pin["sha256"],
            "pinned file identity: " + str(path))


def write_once(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()
    require(len(raw) <= FILE_LIMIT, "launcher result cap")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def file_identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": digest(data)}


def current_output_bytes(directories):
    total = 0
    largest = 0
    for directory in directories:
        if directory.exists():
            for path in directory.iterdir():
                if path.is_file():
                    size = path.stat().st_size
                    total += size
                    largest = max(largest, size)
    return total, largest


def terminate_group(process):
    if process is not None and process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    outer_deadline = time.monotonic()+80
    raw = (ROOT/"HEAD_FREEZE.json").read_bytes()
    require(digest(raw) == args.freeze_sha256, "HEAD_FREEZE identity")
    freeze = json.loads(raw)
    require(freeze["schema"] == "hepta.m02.single-head-execution-freeze.v1",
            "freeze schema")
    require(Path(sys.executable).resolve() == Path(freeze["python_executable"]["path"]).resolve(),
            "fixed interpreter path")
    verify(freeze["python_executable"])
    for pin in freeze["source_files"]:
        verify(pin)
    require(not (ROOT/"execution01").exists(), "an existing worker attempt forbids relaunch")
    out = ROOT/"launcher01"
    out.mkdir(exist_ok=False)
    argv = [freeze["python_executable"]["path"], "-I", "-B",
            str(ROOT/"run_single_head_once.py"), "--freeze-sha256", args.freeze_sha256]
    write_once(out/"STARTED.json", {
        "schema": "hepta.m02.single-head-launcher-started.v1",
        "freeze_sha256": args.freeze_sha256, "argv": argv, "pid": os.getpid(),
        "wall_time_ns": time.time_ns(), "outer_wall_seconds": 80,
        "automatic_retry": False, "new_worker_invocations_authorized_by_this_launcher": 1})
    result = {
        "schema": "hepta.m02.single-head-launcher-result.v1",
        "freeze_sha256": args.freeze_sha256, "argv": argv,
        "passed": False, "worker_invocations": 0, "automatic_retry": False,
        "timeout": False, "termination_reason": None, "streams_truncated": False}
    process = None
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
        environment = os.environ.copy()
        for name in freeze["single_thread_environment"]:
            environment[name] = "1"
        with (out/"stdout.bin").open("xb") as stdout, (out/"stderr.bin").open("xb") as stderr:
            process = subprocess.Popen(
                argv, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, start_new_session=True)
            result["worker_invocations"] = 1
            result["worker_pid"] = process.pid
            while process.poll() is None:
                total, largest = current_output_bytes([out, ROOT/"execution01"])
                if time.monotonic() >= outer_deadline:
                    result["timeout"] = True
                    result["termination_reason"] = "outer_wall_timeout_80s"
                    terminate_group(process)
                    break
                if total > TOTAL_LIMIT or largest > FILE_LIMIT:
                    result["termination_reason"] = "output_byte_limit"
                    terminate_group(process)
                    break
                time.sleep(0.05)
            result["exit_code"] = process.wait(timeout=5)
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        worker_result = ROOT/"execution01"/"RESULT.json"
        result["worker_result_exists"] = worker_result.is_file()
        if worker_result.is_file():
            require(worker_result.stat().st_size <= FILE_LIMIT, "worker RESULT cap")
            data = worker_result.read_bytes()
            result["worker_result_identity"] = {"bytes": len(data), "sha256": digest(data)}
            worker = json.loads(data)
            require(worker["freeze_sha256"] == args.freeze_sha256
                    and worker["runtime"]["pid"] == process.pid, "worker result ownership")
            result["worker_protocol_completed"] = bool(worker["protocol_completed"])
            result["head_constructed"] = bool(worker["head_constructed"])
            result["transfer_A_positive"] = bool(worker["transfer_A_positive"])
            result["direct_B_positive"] = bool(worker["direct_B_positive"])
            result["passed"] = (result["exit_code"] == 0 and worker["passed"]
                                and worker["protocol_completed"] and not result["timeout"]
                                and result["termination_reason"] is None)
        else:
            result["passed"] = False
            result["worker_protocol_completed"] = False
        for pin in freeze["source_files"]:
            verify(pin)
        require((ROOT/"HEAD_FREEZE.json").read_bytes() == raw, "freeze changed")
        total, largest = current_output_bytes([out, ROOT/"execution01"])
        require(total <= TOTAL_LIMIT and largest <= FILE_LIMIT, "final output caps")
        result["output_bytes_before_launcher_RESULT"] = total
    except BaseException as exc:
        terminate_group(process)
        result["passed"] = False
        result["error"] = {"type": type(exc).__name__, "message": str(exc),
                           "traceback": traceback.format_exc()}
        if process is not None:
            result["exit_code"] = process.returncode
    finally:
        result["elapsed_seconds"] = time.perf_counter()-started
        result["child_user_cpu_seconds"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
        result["child_system_cpu_seconds"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
        for name in ("stdout.bin", "stderr.bin"):
            path = out/name
            if path.is_file():
                result[name] = file_identity(path)
        result["worker_result_exists"] = (ROOT/"execution01"/"RESULT.json").is_file()
        write_once(out/"RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "exit_code": result.get("exit_code"),
                      "elapsed_seconds": result["elapsed_seconds"], "timeout": result["timeout"],
                      "worker_result_exists": result["worker_result_exists"],
                      "result": str(out/"RESULT.json")}, allow_nan=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
