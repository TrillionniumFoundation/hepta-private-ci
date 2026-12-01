"""One observer for the two public matched-GD controls; no retry or private data."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import select
import signal
import subprocess
import sys
import time

AS_BYTES = 512 << 20
OUTPUT_BYTES = 1 << 20
OWNER_LOG_BYTES = 64 << 10
CHILD_LOG_BYTES = 256 << 10
WHOLE_WALL = 30
WHOLE_CPU = 20
CLEANUP_WALL = 2


def read(path, cap=1 << 20):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular bounded file required")
    with path.open("rb") as stream:
        data = stream.read(cap + 1)
    if len(data) > cap:
        raise ValueError("complete file cap")
    return data


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())


def save_json(path, value):
    raw = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    if len(raw) > OWNER_LOG_BYTES:
        raise ValueError("observer receipt cap")
    save(path, raw)


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def authenticate(root, plan):
    observed = {}
    for name, expected in plan["source_files"].items():
        if Path(name).name != name or not name.endswith((".py", ".json", ".md")):
            raise ValueError("flat source name")
        actual = pin(read(root / name))
        if actual != expected:
            raise ValueError("source identity: " + name)
        observed[name] = actual
    return observed


def closed_inventory(out):
    result, total = {}, 0
    for path in sorted(out.rglob("*")):
        if path.is_symlink():
            raise ValueError("no output symlink")
        if path.is_dir():
            if path != out / "owner":
                raise ValueError("unexpected output directory")
            continue
        if not path.is_file():
            raise ValueError("regular closed output")
        raw = read(path)
        total += len(raw)
        if len(result) >= 32 or total > OUTPUT_BYTES:
            raise ValueError("complete output cap")
        result[str(path.relative_to(out))] = pin(raw)
    return result, total


def main():
    started = time.monotonic()
    plan_path, expected, destination = sys.argv[1:]
    root = Path(__file__).resolve().parent
    raw = read(plan_path)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("plan whole identity")
    plan = json.loads(raw)
    if (plan["status"] != "FROZEN_FOR_ONE_PUBLIC_CONTROL_PROCESS"
            or str(root) != plan["source_directory"]
            or str(Path(destination).absolute()) != plan["output_directory"]):
        raise ValueError("frozen source/output identity")
    out = Path(destination)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    save(out / "CONTROL_PLAN.original.json", raw)
    sync_dir(out); sync_dir(out.parent)
    result = {
        "schema": "hepta-matched-gd128-public-controls-observer-v1",
        "request_id": plan["request_id"], "status": "STARTED",
        "owner_pid": None, "owner_reaped": False, "owner_exit": None,
        "owner_wait4_cpu_seconds": None, "owner_timeout": False,
        "spawn_attempted": False, "owner_processes_started": 0,
        "launch_acknowledgement": "NOT_SENT",
        "controls_expected": 2, "controls_passed": None,
        "descendant_cleanup_complete": False,
        "whole_child_tree_cpu_accounting_complete": False,
        "private_inputs": 0, "models": 0, "provider_calls": 0,
        "automatic_retry": False, "close_errors": [],
    }
    process = pidfd = stdout = stderr = None
    owner_started = None

    def owner_limits():
        # Keep hard CPU >=16 until the owner creates its single test child.
        # This owner has a default fatal soft CPU limit of 1 and later lowers
        # its own hard limit to 2. The test child separately installs 15/16.
        resource.setrlimit(resource.RLIMIT_CPU, (1, 16))
        resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (OWNER_LOG_BYTES, CHILD_LOG_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        signal.signal(signal.SIGXCPU, signal.SIG_DFL)

    def reap(nonblocking=False):
        got, status, usage = os.wait4(process.pid, os.WNOHANG if nonblocking else 0)
        if got == 0:
            return False
        if got != process.pid:
            raise RuntimeError("owner wait identity")
        result.update(
            owner_reaped=True, owner_wait4_cpu_seconds=usage.ru_utime + usage.ru_stime,
            owner_max_rss_kib=usage.ru_maxrss, owner_wait_status=status,
            owner_exit=os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
            owner_signal=os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
            owner_wall_seconds_to_wait=time.monotonic() - owner_started,
        )
        process.returncode = (result["owner_exit"] if result["owner_signal"] is None
                              else -result["owner_signal"])
        return True

    def kill_and_reap():
        if process is None or result["owner_reaped"]:
            return
        # PID/PGID is still held by this exact unreaped session-leader child.
        # Its reviewed control child inherits this group; neither source forks
        # any further process. Never signal a numeric PGID after leader reap.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        until = time.monotonic() + CLEANUP_WALL
        while not reap(nonblocking=True):
            if time.monotonic() >= until:
                raise TimeoutError("observer terminal unknown")
            time.sleep(0.01)

    try:
        if sys.implementation.name != "cpython" or not ((3, 11) <= sys.version_info[:2] < (3, 15)):
            raise ValueError("declared CPython interface domain")
        if sys.platform != "linux" or not hasattr(os, "pidfd_open"):
            raise ValueError("Linux pidfd contract")
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise ValueError("default SIGCHLD required")
        hard_cpu = resource.getrlimit(resource.RLIMIT_CPU)[1]
        hard_file = resource.getrlimit(resource.RLIMIT_FSIZE)[1]
        if hard_cpu != resource.RLIM_INFINITY and hard_cpu < 16:
            raise ValueError("inherited CPU hard limit")
        if hard_file != resource.RLIM_INFINITY and hard_file < CHILD_LOG_BYTES:
            raise ValueError("inherited output hard limit")
        resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        signal.signal(signal.SIGXCPU, signal.SIG_DFL)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        result["source_before"] = authenticate(root, plan)
        executable = Path(sys.executable).resolve()
        executable_pin = pin(read(executable, 64 << 20))
        result["runtime"] = {
            "python_version": sys.version, "implementation": sys.implementation.name,
            "platform": sys.platform, "machine": platform.machine(),
            "python_executable": str(executable), "python_executable_pin": executable_pin,
            "affinity": sorted(os.sched_getaffinity(0)),
            "not_a_private_numeric_profile": True,
        }
        request = {
            "request_id": plan["request_id"], "plan": pin(raw),
            "argv": [sys.executable, "-B", str(root / "control_once.py"),
                     str(Path(plan_path).absolute()), expected, str(out / "owner")],
            "body_cpu_soft_hard": [15, 16], "body_wall_seconds": 20,
            "whole_accepted_cpu_seconds": WHOLE_CPU,
            "whole_observer_deadline_seconds": WHOLE_WALL,
            "emergency_cleanup_seconds": CLEANUP_WALL,
            "address_space_bytes": AS_BYTES, "complete_output_bytes": OUTPUT_BYTES,
            "test_processes": 1, "controls": 2, "request_replay_allowed": False,
        }
        save_json(out / "REQUEST.json", request); sync_dir(out)
        stdout = (out / "OWNER_STDOUT.log").open("xb")
        stderr = (out / "OWNER_STDERR.log").open("xb")
        if time.process_time() >= 1:
            raise TimeoutError("observer setup CPU reserve exhausted before spawn")
        if time.monotonic() - started >= WHOLE_WALL:
            raise TimeoutError("observer setup wall budget")
        environment = {k: v for k, v in os.environ.items()
                       if not k.startswith("PYTHON") and k not in
                       ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")}
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        result["spawn_attempted"] = True
        result["launch_acknowledgement"] = "UNKNOWN"
        owner_started = time.monotonic()
        process = subprocess.Popen(request["argv"], stdin=subprocess.DEVNULL,
            stdout=stdout, stderr=stderr, cwd=root, env=environment,
            preexec_fn=owner_limits, start_new_session=True)
        result.update(owner_pid=process.pid, owner_processes_started=1,
                      launch_acknowledgement="ACK")
        resource.setrlimit(resource.RLIMIT_CPU, (1, 2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (OWNER_LOG_BYTES, OWNER_LOG_BYTES))
        pidfd = os.pidfd_open(process.pid, 0)
        save_json(out / "OWNER_STARTED.json", {
            "pid": process.pid, "pgid": process.pid, "source": result["source_before"],
            "observer_self_cpu_soft_hard": [1, 2],
        })
        remaining = max(0, started + WHOLE_WALL - CLEANUP_WALL - time.monotonic())
        if not select.select([pidfd], [], [], remaining)[0]:
            result["owner_timeout"] = True
            kill_and_reap()
        else:
            reap()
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
    if result["owner_reaped"]:
        try:
            owner = json.loads(read(out / "owner" / "RESULT.json", 32768))
            result["owner_result_pin"] = pin(read(out / "owner" / "RESULT.json", 32768))
            if (owner.get("schema") != "hepta-matched-gd128-public-controls-owner-v1"
                    or owner.get("request_id") != plan["request_id"]):
                raise ValueError("owner result identity")
            result["owner_status"] = owner["status"]
            result["controls_passed"] = owner.get("controls_passed_returned_prefix")
            known_child = (owner.get("reaped") is True
                           and owner.get("test_processes_started") == 1
                           and owner.get("launch_acknowledgement") == "ACK")
            result["descendant_cleanup_complete"] = known_child
            result["whole_child_tree_cpu_accounting_complete"] = known_child
            # Linux wait4(owner) includes usage of the test child that owner
            # already waited. Do NOT add owner.child_waited_cpu a second time.
            result["cost_accounting"] = "owner wait4 inclusive + observer self; no nested double count"
            if known_child:
                files, total = closed_inventory(out)
                result.update(files=files, output_bytes_before_final_receipt=total)
            else:
                result["owner_output_tree_not_traversed"] = True
            if (result["status"] != "STARTED" or result["owner_exit"] != 0
                    or result["owner_timeout"] or not known_child
                    or owner["status"] != "PASS" or result["controls_passed"] != 2
                    or result["close_errors"]):
                raise RuntimeError("owner terminal/controls contract")
            result["source_after"] = authenticate(root, plan)
            if result["source_after"] != result["source_before"]:
                raise ValueError("source after differs")
            result["status"] = "PASS"
        except BaseException as exc:
            result.update(status="FAILED", qualification_error={
                "type": type(exc).__name__, "message": str(exc)[:1000]})
    else:
        result.update(status="FAILED", owner_output_tree_not_traversed=True)
    result["observer_self_cpu_seconds_before_final_write"] = time.process_time()
    result["wall_seconds_before_final_write"] = time.monotonic() - started
    result["whole_cpu_seconds_before_final_write"] = (
        result["owner_wait4_cpu_seconds"] + result["observer_self_cpu_seconds_before_final_write"]
        if result["whole_child_tree_cpu_accounting_complete"] else None)
    if result["status"] == "PASS":
        if (result["whole_cpu_seconds_before_final_write"] > WHOLE_CPU
                or result["wall_seconds_before_final_write"] > WHOLE_WALL):
            result.update(status="FAILED", budget_exceeded_after_readback=True)
    result["observer_final_write_and_interpreter_tail_excluded"] = True
    result["hard_kill_may_leave_unobserved_descendant_cost"] = not result["whole_child_tree_cpu_accounting_complete"]
    # Reserve the maximum bounded final receipt rather than filling the cap.
    if result.get("output_bytes_before_final_receipt", 0) + OWNER_LOG_BYTES > OUTPUT_BYTES:
        result.update(status="FAILED", output_reserve_exceeded=True)
    save_json(out / "OBSERVER_RESULT.json", result); sync_dir(out)
    print(json.dumps({"status": result["status"], "owner_reaped": result["owner_reaped"],
                      "controls_passed": result["controls_passed"],
                      "whole_cpu_seconds_before_final_write": result["whole_cpu_seconds_before_final_write"],
                      "wall_seconds_before_final_write": result["wall_seconds_before_final_write"]}), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
