"""One frozen shared-margin qualification; create-only run guard, no retry."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
ACTUAL = ROOT / "actual_v1"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with open(path, "xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def source_state(pins):
    found = {}
    for name, pin in pins.items():
        path = SOURCE / name
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("SOURCE_NOT_REGULAR:" + name)
        with open(path, "rb") as stream:
            raw = stream.read(pin["bytes"] + 1)
        found[name] = identity(raw)
        if found[name] != pin:
            raise RuntimeError("SOURCE_PIN:" + name)
    return found


def main():
    if sys.platform != "linux":
        raise RuntimeError("LINUX_REQUIRED")
    resource.setrlimit(resource.RLIMIT_AS, (384 << 20, 384 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    pins_raw = (ROOT / "ROOT_SOURCE_PINS_V1.json").read_bytes()
    pins = json.loads(pins_raw)
    before = source_state(pins)
    ACTUAL.mkdir(exist_ok=False)
    command = [sys.executable, "-I", "-B", str(SOURCE / "qualify_shared_margin.py"),
               "--out", str(ACTUAL / "qualification_v1")]
    report = {"schema": "pft.shared-margin.root-outer.v1", "state": "STARTED",
              "command": command, "attempts": 1, "source_pins": identity(pins_raw),
              "sources_before": before, "whole_child_cost": None, "terminal": None,
              "scope": {"qualifier_invocations": 1, "model_calls": 0,
                        "network_calls": 0, "old_suite_calls": 0},
              "limits": {"wall_seconds": 35, "cleanup_seconds": 5,
                         "outer_as_bytes": 384 << 20, "outer_cpu_soft_seconds": 25,
                         "outer_cpu_hard_seconds": 30, "file_size_bytes": 1 << 20,
                         "child_as_bytes": 256 << 20, "child_cpu_soft_seconds": 15,
                         "child_cpu_hard_seconds": 20, "child_wall_alarm_seconds": 30},
              "runtime": {"python": sys.version, "executable": sys.executable}}
    save(ACTUAL / "STARTED_V1.json", report)
    started = time.monotonic()
    pid = os.fork()
    if pid == 0:
        try:
            os.setsid()
            os.nice(15)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            out = os.open(ACTUAL / "stdout.json", flags, 0o600)
            err = os.open(ACTUAL / "stderr.log", flags, 0o600)
            os.dup2(out, 1)
            os.dup2(err, 2)
            os.close(out)
            os.close(err)
            os.chdir(SOURCE)
            os.execv(sys.executable, command)
        except BaseException as error:
            os.write(2, (type(error).__name__ + ":" + str(error) + "\n").encode())
            os._exit(126)
    waited = None
    killed = False
    deadline = started + 35
    while time.monotonic() < deadline + 5:
        found = os.wait4(pid, os.WNOHANG)
        if found[0] == pid:
            waited = found
            break
        if not killed and time.monotonic() >= deadline:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            killed = True
        time.sleep(0.01)
    report["child_pid"] = pid
    report["kill_sent"] = killed
    report["fork_to_observation_wall_seconds"] = time.monotonic() - started
    if waited is None:
        report["state"] = "UNKNOWN_UNREAPED_NO_RETRY"
        save(ACTUAL / "OUTER_RESULT_V1.json", report)
        print(json.dumps({"state": report["state"], "path": str(ACTUAL)}))
        return 2
    _, status, usage = waited
    report["terminal"] = {"wait_status": status, "exit_code": os.waitstatus_to_exitcode(status),
                          "reaped": True}
    report["whole_child_cost"] = {"cpu_user_seconds": usage.ru_utime,
                                  "cpu_system_seconds": usage.ru_stime,
                                  "cpu_total_seconds": usage.ru_utime + usage.ru_stime,
                                  "max_rss_kib": usage.ru_maxrss,
                                  "scope": "Unique reaped qualifier process including startup/exit; Linux ru_maxrss KiB."}
    try:
        after = source_state(pins)
        report["sources_after"] = after
        report["sources_unchanged"] = before == after
        out = (ACTUAL / "stdout.json").read_bytes()
        err = (ACTUAL / "stderr.log").read_bytes()
        report["stdout"] = identity(out)
        report["stderr"] = identity(err)
        if len(out) > 262144 or len(err) > 262144:
            raise RuntimeError("OUTPUT_CAP")
        saved = (ACTUAL / "qualification_v1" / "QUALIFICATION_RESULT.json").read_bytes()
        result = json.loads(saved)
        report["result_file"] = identity(saved)
        report["complete_stdout_equals_result"] = out == saved
        report["qualifier_counts"] = {k: result[k] for k in
            ("api_attempted", "api_returned", "api_rejected", "assertions_attempted",
             "assertions_passed", "total_admitted_arithmetic")}
        checks = {"exit_zero": report["terminal"]["exit_code"] == 0,
                  "not_killed": not killed, "sources_unchanged": before == after,
                  "result_equals_stdout": out == saved,
                  "status_passed": result["status"] == "passed",
                  "api_counts": (result["api_attempted"], result["api_returned"], result["api_rejected"]) == (32, 22, 10),
                  "all_32_records": len(result["records"]) == 32 and all(r["passed"] for r in result["records"]),
                  "assertions_all_passed": result["assertions_attempted"] == result["assertions_passed"],
                  "zero_model_calls": result["scope"]["model_calls"] == 0}
        report["checks"] = checks
        report["state"] = "QUALIFIED" if all(checks.values()) else "FAILED_PRESERVED_NO_RETRY"
    except Exception as error:
        report.update(state="FAILED_PRESERVED_NO_RETRY", error_type=type(error).__name__, error=str(error))
    save(ACTUAL / "OUTER_RESULT_V1.json", report)
    print(json.dumps({"state": report["state"], "terminal": report["terminal"],
                      "whole_child_cost": report["whole_child_cost"],
                      "fork_to_observation_wall_seconds": report["fork_to_observation_wall_seconds"],
                      "qualifier_counts": report.get("qualifier_counts"), "path": str(ACTUAL)}, sort_keys=True))
    return 0 if report["state"] == "QUALIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
