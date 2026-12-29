"""Five actual subprocess controls; no repository/model module imports."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

CASES = (
    ("P01", "positive", True),
    ("P02", "false-result", False),
    ("P03", "nonzero-result", False),
    ("P04", "terminal-collision", False),
    ("P05", "positive", False),
)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def owned(argv, directory):
    start = time.monotonic_ns()
    process = None
    result = {"argv": argv, "pid": None, "returncode": None, "completion_known": False, "errors": []}
    with (directory / "outer.stdout").open("xb") as out, (directory / "outer.stderr").open("xb") as err:
        try:
            process = subprocess.Popen(argv, stdout=out, stderr=err)
            result["pid"] = process.pid
            write(directory / "OUTER_LAUNCHED.json", {"pid": process.pid})
            pid, status, usage = os.wait4(process.pid, 0)
            require(pid == process.pid, "owned outer PID")
            process.returncode = os.waitstatus_to_exitcode(status)
            result.update(returncode=process.returncode, completion_known=True,
                          user_seconds=usage.ru_utime, system_seconds=usage.ru_stime,
                          maxrss_native_units=usage.ru_maxrss)
        except BaseException:
            result["errors"].append(traceback.format_exc())
        finally:
            if process is not None and not result["completion_known"]:
                try:
                    pid, status, usage = os.wait4(process.pid, 0)
                    require(pid == process.pid, "owned cleanup PID")
                    process.returncode = os.waitstatus_to_exitcode(status)
                    result.update(returncode=process.returncode, completion_known=True,
                                  user_seconds=usage.ru_utime, system_seconds=usage.ru_stime,
                                  maxrss_native_units=usage.ru_maxrss)
                except BaseException:
                    result["errors"].append(traceback.format_exc())
            for stream in (out, err):
                try:
                    stream.flush()
                    os.fsync(stream.fileno())
                except BaseException:
                    result["errors"].append(traceback.format_exc())
    result["wall_ns_including_raw_capture"] = time.monotonic_ns() - start
    write(directory / "OUTER_PROCESS.json", result)
    require(result["completion_known"] and not result["errors"], "outer completion/capture unknown")
    return result

def one(root, name, mode, optimized, outer, probe):
    started = time.monotonic_ns()
    directory = root / name
    directory.mkdir()
    output = directory / "run"
    executable = Path(sys.executable).resolve()
    pins = []
    for path in (executable, outer, probe):
        raw = path.read_bytes()
        pins.append({"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    plan = {"schema": "hepta.hcsn.native-event-execution-plan.v2", "identity": "hardening-v2-" + name,
            "argv": [str(executable), "-I", str(probe), mode, str(output)],
            "cwd": str(directory), "pins": pins, "native_schema": "hepta.hcsn.io-hardening-probe.v2",
            "checks": 1, "rows": 0}
    plan_path = directory / "PLAN.json"
    plan_pin = write(plan_path, plan)
    argv = [str(executable), "-I"] + (["-O"] if optimized else []) + [
        str(outer), str(plan_path), plan_pin, str(output)]
    write(directory / "REQUEST.json", {"argv": argv, "new_model_calls": 0})
    actual = owned(argv, directory)
    start = read(output / "START.json")
    require(start["optimize"] == (1 if optimized else 0), "actual interpreter optimizer flag")
    if name == "P01":
        finish = read(output / "FINISH.json")
        require(actual["returncode"] != 0 and finish["status"] == "failed", "optimized outer refusal")
        require(finish["child_dispatch_attempts"] == 0 and finish["child_pid"] is None, "no child on optimized interpreter")
        require("source_before" not in finish and not (output / "PROBE_ENTERED.json").exists(), "refuse before source/child")
    else:
        require((output / "PROBE_ENTERED.json").is_file(), "actual probe entered")
        native = read(output / "stdout.json")
        require(native["passed"] is (mode != "false-result"), "complete actual probe JSON")
        require((output / "stderr.txt").read_text() == "frozen Python I/O probe; no model or native execution\n", "complete actual stderr")
        if name == "P04":
            failure = read(output / "TERMINAL_FAILURE.json")
            finish = failure["last_report"]
            require(actual["returncode"] != 0 and failure["status"] == "failed", "terminal publication failure fails outer")
            require((output / "FINISH.json").is_dir() and finish["validation_passed"] is True, "actual late publication collision")
        else:
            finish = read(output / "FINISH.json")
            expected = name == "P05"
            require((actual["returncode"] == 0) is expected and (finish["status"] == "passed") is expected, "actual final outer verdict")
            require(finish["native_report_passed"] is (mode != "false-result"), "record actual native field independently")
        require(finish["child_dispatch_attempts"] == 1 and finish["child_completion_known"] is True, "one actually completed probe")
        require(finish["child_returncode"] == (3 if name == "P03" else 0), "real probe return status")
        require(finish["source_before"] == finish["source_after"], "pinned inputs unchanged")
    result = {"case": name, "passed": True, "outer_pid": actual["pid"],
              "probe_pid": finish["child_pid"], "probe_dispatch_attempts": finish["child_dispatch_attempts"],
              "new_model_calls": 0, "new_native_calls": 0,
              "wall_ns_before_case_terminal": time.monotonic_ns() - started}
    write(directory / "RESULT.json", result)
    return result


def main():
    require(sys.flags.optimize == 0, "control harness requires optimize=0")
    require(len(sys.argv) == 4, "usage: python_controls.py new-output-directory outer.py io_probe.py")
    root, outer, probe = (Path(arg).resolve() for arg in sys.argv[1:])
    root.mkdir(exist_ok=False)
    sources = [Path(__file__).resolve(), outer, probe]
    before = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    report = {"schema": "hepta.hcsn.io-hardening-python-controls.v2", "status": "failed",
              "source_before": before, "attempted": [], "completed": [],
              "new_model_calls": 0, "new_native_calls": 0, "unknown_incomplete_processes": None}
    write(root / "START.json", report)
    try:
        for name, mode, optimized in CASES:
            report["attempted"].append(name)
            report["completed"].append(one(root, name, mode, optimized, outer, probe))
        after = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
        report["source_after"] = after
        require(after == before, "controls source unchanged")
        require(sum(row["probe_dispatch_attempts"] for row in report["completed"]) == 4, "four I/O-only probe calls")
        report.update(status="passed", unknown_incomplete_processes=0)
    except BaseException:
        report["error"] = traceback.format_exc()
    report["not_attempted"] = [name for name, _, _ in CASES if name not in report["attempted"]]
    write(root / "FINISH.json", report)
    print(json.dumps({"status": report["status"], "attempted": len(report["attempted"]),
                      "completed": len(report["completed"]), "new_model_calls": 0}), flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
