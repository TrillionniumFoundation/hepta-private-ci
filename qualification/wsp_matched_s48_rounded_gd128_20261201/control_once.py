"""One source-bound public matched-GD control child; no original arrays."""
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import time

LOG_BYTES_EACH = 256 << 10
AS_BYTES = 512 << 20
BODY_CPU = (15, 16)
BODY_WALL = 20
CLEANUP_WALL = 2
EXPECTED = ("exact_target_endpoint_and_omitted_constraint", "downward_rate_and_failure_prefixes")


def read(path, cap=1 << 20):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular control file required")
    with path.open("rb") as stream:
        data = stream.read(cap + 1)
    if len(data) > cap:
        raise ValueError("bounded complete control file")
    return data


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())


def save_json(path, value):
    raw = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    if len(raw) > 32768:
        raise ValueError("control receipt cap")
    save(path, raw)


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def authenticate(source_root, plan):
    observed = {}
    for name, expected in plan["source_files"].items():
        if Path(name).name != name or not name.endswith((".py", ".json", ".md")):
            raise ValueError("flat source names only")
        data = read(source_root / name)
        if pin(data) != expected:
            raise ValueError("source identity: " + name)
        observed[name] = data
    return observed


def main():
    started, cpu = time.monotonic(), time.process_time()
    plan_path, expected, destination = sys.argv[1:]
    root = Path(__file__).resolve().parent
    raw = read(plan_path)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("control plan identity")
    plan = json.loads(raw)
    if plan["status"] != "FROZEN_FOR_ONE_PUBLIC_CONTROL_PROCESS":
        raise ValueError("control not frozen")
    if os.getpgrp() != os.getpid():
        raise ValueError("use the dedicated observer-owned session")
    if str(root) != plan["source_directory"]:
        raise ValueError("fixed source directory")
    if str(Path(destination).absolute()) != str(Path(plan["output_directory"]) / "owner"):
        raise ValueError("fixed owner directory")
    source = authenticate(root, plan)
    out = Path(destination)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name, data in source.items():
        save(out / (name + ".original"), data)
    save(out / "CONTROL_PLAN.original.json", raw)
    sync_dir(out); sync_dir(out.parent)
    result = {
        "schema": "hepta-matched-gd128-public-controls-owner-v1",
        "request_id": plan["request_id"], "status": "STARTED",
        "pid": None, "reaped": False, "child_exit": None,
        "child_waited_cpu_seconds": None, "timeout": False,
        "spawn_attempted": False, "test_processes_started": 0,
        "controls_expected": 2, "controls_passed_returned_prefix": None,
        "new_private_inputs": 0,
        "models_loaded": 0, "numpy_imports_by_reviewed_sources": 0,
        "child_group": "inherits observer-owned group",
        "close_errors": [], "launch_acknowledgement": "NOT_SENT",
    }
    process = pidfd = None
    child_started = None

    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, BODY_CPU)
        resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (LOG_BYTES_EACH, LOG_BYTES_EACH))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)

    def reap(nonblocking=False):
        got, status, usage = os.wait4(process.pid, os.WNOHANG if nonblocking else 0)
        if got == 0:
            return False
        if got != process.pid:
            raise RuntimeError("waited identity")
        result.update(reaped=True, child_waited_cpu_seconds=usage.ru_utime + usage.ru_stime,
                      child_max_rss_kib=usage.ru_maxrss, wait_status=status,
                      child_exit=os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
                      child_signal=os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
                      child_wall_seconds_to_wait=time.monotonic() - child_started)
        process.returncode = (result["child_exit"] if result["child_signal"] is None
                              else -result["child_signal"])
        return True

    def kill_and_reap():
        if process is None or result["reaped"]:
            return
        # The direct PID is still our unreaped child if pidfd_open failed.
        try:
            if pidfd is None:
                os.kill(process.pid, signal.SIGKILL)
            else:
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
        except ProcessLookupError:
            pass
        until = time.monotonic() + CLEANUP_WALL
        while not reap(nonblocking=True):
            if time.monotonic() >= until:
                raise TimeoutError("control terminal unknown")
            time.sleep(0.01)

    stdout = stderr = None
    try:
        hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
        if hard != resource.RLIM_INFINITY and hard < 16:
            raise ValueError("inherited CPU hard limit below 16")
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise ValueError("default SIGCHLD required")
        stdout = (out / "STDOUT.log").open("xb")
        stderr = (out / "STDERR.log").open("xb")
        bootstrap = (
            "import runpy,sys; root=sys.argv[1]; sys.path.insert(0,root); "
            "sys.argv=[root+'/test_matched_gd128.py']; "
            "runpy.run_path(sys.argv[0],run_name='__main__')"
        )
        environment = {k: v for k, v in os.environ.items()
                       if not k.startswith("PYTHON") and k not in
                       ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")}
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        if time.process_time() >= 1:
            raise TimeoutError("owner setup CPU reserve exhausted before spawn")
        result["spawn_attempted"] = True
        result["launch_acknowledgement"] = "UNKNOWN"
        child_started = time.monotonic()
        # No new group: observer can stop owner and this one control child.
        process = subprocess.Popen([sys.executable, "-I", "-B", "-c", bootstrap, str(root)],
            stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, cwd=root,
            start_new_session=False, preexec_fn=limits, env=environment)
        result.update(pid=process.pid, test_processes_started=1,
                      launch_acknowledgement="ACK")
        # The child inherited the previously admitted hard limit and has
        # already installed 15/16. This owner's independent reserve is 1/2.
        resource.setrlimit(resource.RLIMIT_CPU, (1, 2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 10, 64 << 10))
        pidfd = os.pidfd_open(process.pid, 0)
        save_json(out / "CHILD_STARTED.json", {
            "pid": process.pid, "owner_pid": os.getpid(), "pgid": os.getpgrp(),
            "child_cpu_soft_hard": list(BODY_CPU), "child_wall_seconds": BODY_WALL,
            "address_space_bytes": AS_BYTES, "log_file_bytes_each": LOG_BYTES_EACH,
            "owner_self_cpu_soft_hard": [1, 2], "owner_file_bytes": 64 << 10,
            "automatic_retry": False,
        })
        remaining = max(0, child_started + BODY_WALL - time.monotonic())
        if not select.select([pidfd], [], [], remaining)[0]:
            result["timeout"] = True
            kill_and_reap()
        else:
            reap()
        if (not result["reaped"] or result["child_exit"] != 0 or result["timeout"]
                or result["child_waited_cpu_seconds"] > 15
                or result["child_wall_seconds_to_wait"] > 20):
            raise RuntimeError("control child did not meet body contract")
        authenticate(root, plan)
        result["source_after_equal"] = True
    except BaseException as exc:
        result.update(status="FAILED", error={"type": type(exc).__name__,
                                             "message": str(exc)[:1000]})
        try:
            kill_and_reap()
        except BaseException as cleanup:
            result["cleanup_error"] = {"type": type(cleanup).__name__,
                                        "message": str(cleanup)[:1000]}
    finally:
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException as exc:
                result["close_errors"].append(type(exc).__name__)
        for stream in (stdout, stderr):
            if stream is not None:
                try:
                    stream.flush(); os.fsync(stream.fileno()); stream.close()
                except BaseException as exc:
                    result["close_errors"].append(type(exc).__name__)
    if result["reaped"]:
        try:
            prefix = []
            result["control_receipts_returned_prefix"] = prefix
            result["controls_passed_returned_prefix"] = 0
            for line in read(out / "STDOUT.log", LOG_BYTES_EACH).decode().splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                if (len(prefix) >= 2 or item.get("control") != EXPECTED[len(prefix)]
                        or item.get("status") != "PASS"):
                    break
                prefix.append(item)
                result["controls_passed_returned_prefix"] = len(prefix)
            result["control_receipts_returned_prefix"] = prefix
            result["controls_passed_returned_prefix"] = len(prefix)
        except BaseException as exc:
            result["control_receipt_prefix_error"] = type(exc).__name__
    if result["status"] == "STARTED":
        try:
            stdout_raw, stderr_raw = read(out / "STDOUT.log", LOG_BYTES_EACH), read(out / "STDERR.log", LOG_BYTES_EACH)
            records = [json.loads(line) for line in stdout_raw.decode().splitlines() if line.strip()]
            if (len(records) != 2 or tuple(x.get("control") for x in records) != EXPECTED
                    or any(x.get("status") != "PASS" for x in records)):
                raise ValueError("two exact public control receipts")
            text = stderr_raw.decode()
            if "Ran 2 tests" not in text or not text.rstrip().endswith("OK"):
                raise ValueError("two unittest completions")
            first, second = records[0]["details"], records[1]["details"]
            if (first["iterations"], first["iterate_words"], first["final_Q_words"],
                    first["rational_primitives"]) != (128, 256, 2, 2759):
                raise ValueError("fixed public complete endpoint census")
            if (second["complete_step_cutoff_primitives"], second["capped_attempts"],
                    second["capped_completed"], second["successful_components_returned"]) != (74, 74, 73, 0):
                raise ValueError("fixed public failure-prefix census")
            if result["close_errors"]:
                raise RuntimeError("close receipt incomplete")
            result.update(status="PASS", controls_passed=2, control_receipts=records)
        except BaseException as exc:
            result.update(status="FAILED", error={"type": type(exc).__name__,
                                                 "message": str(exc)[:1000]})
    result["owner_self_cpu_seconds_before_final_write"] = time.process_time() - cpu
    result["whole_cpu_seconds_before_final_write"] = (
        result["owner_self_cpu_seconds_before_final_write"] + result["child_waited_cpu_seconds"]
        if result["reaped"] else None)
    result["wall_seconds_before_final_write"] = time.monotonic() - started
    result["final_write_and_outer_interpreter_tail_excluded"] = True
    if result["reaped"]:
        result["files"] = {p.name: pin(read(p)) for p in sorted(out.iterdir()) if p.is_file()}
    else:
        result["output_tree_not_traversed"] = True
    save_json(out / "RESULT.json", result); sync_dir(out)
    print(json.dumps({"status": result["status"], "reaped": result["reaped"],
                      "controls_passed_returned_prefix": result["controls_passed_returned_prefix"]}), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
