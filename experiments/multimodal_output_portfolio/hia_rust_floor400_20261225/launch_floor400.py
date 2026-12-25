"""One bounded child, one explicit CPU, no automatic retry or cloud allocation."""
import argparse
import datetime
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
from floor400_io import json_bytes, sha, write_new


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (540, 550))
    resource.setrlimit(resource.RLIMIT_AS, (4*1024**3, 4*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64*1024**2, 64*1024**2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-output", type=Path, required=True)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    options = parser.parse_args()
    if options.cpu not in os.sched_getaffinity(0) or options.arguments[:1] != ["--"]:
        raise ValueError("select one actually permitted CPU and an explicit child argument boundary")
    options.control_output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "PYTHONDONTWRITEBYTECODE"):
        env[key] = "1"
    os.sched_setaffinity(0, {options.cpu})
    command = [sys.executable, "-B", str(Path(__file__).with_name("run_floor400_bridge.py")), *options.arguments[1:]]
    result = {"schema": "hepta.rust-floor400.outer-execution.v1",
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "command": command, "single_affinity": options.cpu, "child_wall_limit_seconds": 570,
              "automatic_retry": False, "new_cloud_allocation": False, "execution_stopped": False}
    write_new(options.control_output / "ORIGINAL_PLAN.json", json_bytes(result))
    started = time.monotonic()
    with (options.control_output / "stdout.txt").open("xb") as stdout, (options.control_output / "stderr.txt").open("xb") as stderr:
        proc = None
        try:
            proc = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=env,
                                    start_new_session=True, preexec_fn=limits)
            result["child_spawned"] = True
            try:
                proc.wait(timeout=570)
            except subprocess.TimeoutExpired:
                result["timeout"] = True
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait(timeout=3)
        except Exception as error:
            result.update(exception=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
            if proc is not None and proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    result["owned_group_completion_unknown"] = True
        result.update(child_spawned=proc is not None,
                      exit_code=proc.returncode if proc is not None else 1,
                      execution_stopped=proc is None or proc.poll() is not None,
                      wall_seconds=time.monotonic()-started)
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    for name in ("stdout.txt", "stderr.txt"):
        result[name + "_sha256"] = sha((options.control_output / name).read_bytes())
    write_new(options.control_output / "EXECUTION.json", json_bytes(result))
    print(json.dumps({"exit_code": result["exit_code"], "wall_seconds": result["wall_seconds"],
                      "execution_stopped": result["execution_stopped"]}), flush=True)
    raise SystemExit(result["exit_code"] if isinstance(result["exit_code"], int) and result["exit_code"] >= 0 else 1)


if __name__ == "__main__":
    main()
