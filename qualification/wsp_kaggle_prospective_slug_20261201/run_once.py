"""Own one offline adapter regression process and retain its complete outcome."""
import time
START, CPU_START = time.monotonic(), time.process_time()
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))


def main():
    raw = (ROOT / "PROTOCOL.json").read_bytes()
    if len(sys.argv) != 2 or hashlib.sha256(raw).hexdigest() != sys.argv[1]:
        raise ValueError("exact predeclared protocol")
    protocol = json.loads(raw)
    def authenticate():
        for name, expected in protocol["source_files"].items():
            if pin((ROOT / name).read_bytes()) != expected:
                raise ValueError("whole source mismatch: " + name)
    authenticate()
    out = ROOT / "evidence"
    out.mkdir(mode=0o700)
    write(out / "CLAIM.json", {"protocol": pin(raw), "attempt": 1, "no_retry": True,
          "provider_access": False, "model_access": False})
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    with (out / "STDOUT.log").open("xb") as stdout, (out / "STDERR.log").open("xb") as stderr:
        child = subprocess.Popen([sys.executable, "-B", str(ROOT / "source" / "controls.py")],
                                 stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL,
                                 cwd=ROOT, env=env, start_new_session=True, preexec_fn=child_limits)
        launched = time.monotonic()
        timed_out = False
        while True:
            pid, status, usage = os.wait4(child.pid, os.WNOHANG)
            if pid == child.pid:
                child.returncode = os.waitstatus_to_exitcode(status)
                break
            if time.monotonic() - launched > 10:
                timed_out = True
                os.killpg(child.pid, signal.SIGKILL)
                pid, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
                break
            time.sleep(0.01)
        stdout.flush(); os.fsync(stdout.fileno())
        stderr.flush(); os.fsync(stderr.fileno())
    try:
        os.waitpid(child.pid, os.WNOHANG)
        reaped = False
    except ChildProcessError:
        reaped = True
    authenticate()
    logs = {name: (out / name).read_bytes() for name in ("STDOUT.log", "STDERR.log")}
    controls = [json.loads(line.split(" ", 1)[1]) for line in logs["STDOUT.log"].decode().splitlines()
                if line.startswith("HEPTA_CONTROL ")]
    summaries = [json.loads(line.split(" ", 1)[1]) for line in logs["STDOUT.log"].decode().splitlines()
                 if line.startswith("HEPTA_CONTROL_SUMMARY ")]
    waited = usage.ru_utime + usage.ru_stime
    result = {"schema": "hepta-kaggle-prospective-slug-offline-controls-v1", "protocol": pin(raw),
              "attempts": 1, "child_exit_code": child.returncode, "child_reaped": reaped,
              "timed_out": timed_out, "logs": {name: pin(data) for name, data in logs.items()},
              "control_records": controls, "control_summaries": summaries,
              "waited_child_cpu_seconds": waited, "observer_self_cpu_seconds": time.process_time() - CPU_START,
              "wall_seconds_before_final_write": time.monotonic() - START,
              "final_write_and_interpreter_tail_unmeasured": True,
              "provider_calls": 0, "real_account_reads": 0, "model_calls": 0, "fixture_source_executions": 0,
              "production_installation_performed": False, "historical_ledger_rewritten": False}
    result["whole_cpu_seconds_before_final_write"] = result["waited_child_cpu_seconds"] + result["observer_self_cpu_seconds"]
    result["passed"] = (child.returncode == 0 and reaped and not timed_out and len(controls) == 4
                        and all(item["status"] == "PASS" for item in controls) and len(summaries) == 1
                        and summaries[0]["passed"] == 4 and len(logs["STDERR.log"]) == 0
                        and result["whole_cpu_seconds_before_final_write"] <= 10
                        and result["wall_seconds_before_final_write"] <= 15)
    write(out / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
