"""One bounded stdlib control child; never loads the public model or Torch."""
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


def whole(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    started, cpu = time.monotonic(), time.process_time()
    plan_path, expected, destination = sys.argv[1:]
    source_root = Path(__file__).resolve().parent.parent
    raw = Path(plan_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("control plan identity")
    plan = json.loads(raw)
    if plan["status"] != "FROZEN_FOR_ONE_PUBLIC_CONTROL_PROCESS":
        raise ValueError("control not frozen")
    for name, pin in plan["source_files"].items():
        if whole(source_root / name) != pin:
            raise ValueError("control source identity")
    out = Path(destination)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name in ("edit_contract.py", "test_public_contract.py", "control_once.py"):
        (out / (name + ".original")).write_bytes((source_root / "source" / name).read_bytes())
    (out / "CONTROL_PLAN.original.json").write_bytes(raw)
    result = {"schema": "hepta-capital-public-controls-once-v1", "status": "STARTED",
              "pid": None, "reaped": False, "child_exit": None,
              "child_waited_cpu_seconds": None, "timeout": False,
              "test_processes_started": 0, "controls_expected": 2,
              "Torch_imports_by_reviewed_sources": 0, "real_model_loads": 0,
              "provider_calls": 0, "new_original_predictions": 0}
    process = pidfd = None
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def reap(nonblocking=False):
        pid, status, usage = os.wait4(process.pid, os.WNOHANG if nonblocking else 0)
        if pid == 0:
            return False
        if pid != process.pid:
            raise RuntimeError("waited identity")
        result["reaped"] = True
        result["child_waited_cpu_seconds"] = usage.ru_utime + usage.ru_stime
        result["wait_status"] = status
        result["child_exit"] = os.WEXITSTATUS(status) if os.WIFEXITED(status) else None
        result["child_signal"] = os.WTERMSIG(status) if os.WIFSIGNALED(status) else None
        process.returncode = (result["child_exit"] if result["child_signal"] is None
                              else -result["child_signal"])
        return True
    try:
        with (out / "STDOUT.log").open("xb") as stdout, (out / "STDERR.log").open("xb") as stderr:
            process = subprocess.Popen([sys.executable, "-B",
                str(source_root / "source/test_public_contract.py")],
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                cwd=source_root, start_new_session=True, preexec_fn=limits,
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            result["pid"] = process.pid
            result["test_processes_started"] = 1
            try:
                pidfd = os.pidfd_open(process.pid, 0)
                if not select.select([pidfd], [], [], 10)[0]:
                    result["timeout"] = True
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                if not select.select([pidfd], [], [], 2)[0]:
                    raise TimeoutError("control child terminal unknown")
                reap()
            except BaseException:
                if not result["reaped"]:
                    # This direct PID is still our unreaped child. No new launch.
                    if pidfd is None:
                        os.kill(process.pid, signal.SIGKILL)
                    else:
                        signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                    if pidfd is None:
                        until = time.monotonic() + 2
                        while not reap(nonblocking=True):
                            if time.monotonic() >= until:
                                raise TimeoutError("control fallback terminal unknown")
                            time.sleep(.01)
                    elif select.select([pidfd], [], [], 2)[0]:
                        reap()
                raise
            finally:
                if pidfd is not None:
                    os.close(pidfd)
                stdout.flush(); os.fsync(stdout.fileno())
                stderr.flush(); os.fsync(stderr.fileno())
        if not result["reaped"] or result["child_exit"] != 0 or result["timeout"]:
            raise RuntimeError("control child did not succeed")
        for name, pin in plan["source_files"].items():
            if whole(source_root / name) != pin:
                raise ValueError("control source changed")
        log = (out / "STDERR.log").read_text()
        if "Ran 2 tests" not in log or not log.rstrip().endswith("OK"):
            raise ValueError("exact two unittest completions")
        result.update(status="PASS", controls_passed=2)
    except BaseException as exc:
        result.update(status="FAILED", error={"type": type(exc).__name__, "message": str(exc)[:1000]})
    result["owner_self_cpu_seconds_before_final_write"] = time.process_time() - cpu
    result["whole_cpu_seconds_before_final_write"] = (
        result["owner_self_cpu_seconds_before_final_write"] + result["child_waited_cpu_seconds"]
        if result["reaped"] else None)
    result["wall_seconds_before_final_write"] = time.monotonic() - started
    result["final_write_and_outer_interpreter_tail_excluded"] = True
    result["files"] = {f.name: whole(f) for f in sorted(out.iterdir()) if f.is_file()}
    with (out / "RESULT.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
