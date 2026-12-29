"""V2 qualification outer: explicit checks, optimizer refusal, immutable evidence.

This caller-supplied, pinned execution plan grants no source/serving authority.
Only standard-library imports occur before the optimizer admission check.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import traceback

MAX_CONTROL = 1_048_576
MAX_PINNED_FILE = 67_108_864


def require(condition, label):
    if not condition:
        raise ValueError(label)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def publish(path, value):
    with path.open("xb") as stream:
        stream.write(encoded(value))
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def bounded(path, maximum):
    require(type(maximum) is int and 0 <= maximum <= MAX_PINNED_FILE, "file bound")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    descriptor = os.open(path, flags)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, "regular bounded file")
        parts, observed = [], 0
        while observed <= maximum:
            block = os.read(descriptor, min(65_536, maximum + 1 - observed))
            if not block:
                break
            parts.append(block)
            observed += len(block)
        require(observed <= maximum, "file grew beyond bound")
        after, named = os.fstat(descriptor), os.lstat(path)
        fields = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
        require(stat.S_ISREG(named.st_mode) and fields(before) == fields(after) == fields(named), "file identity changed")
        require(observed == after.st_size, "file length changed")
        return b"".join(parts)
    finally:
        os.close(descriptor)


def snapshot(items):
    require(type(items) is list and 1 <= len(items) <= 512, "pin count")
    values = {}
    for item in items:
        require(type(item) is dict and set(item) == {"path", "bytes", "sha256"}, "pin schema")
        path = item["path"]
        require(type(path) is str and Path(path).is_absolute() and path not in values, "unique absolute pin")
        raw = bounded(path, item["bytes"])
        actual = hashlib.sha256(raw).hexdigest()
        require(len(raw) == item["bytes"] and actual == item["sha256"], "pinned file changed")
        values[path] = {"bytes": len(raw), "sha256": actual}
    return values


def validate_plan(plan):
    require(type(plan) is dict and set(plan) == {
        "schema", "identity", "argv", "cwd", "pins", "native_schema", "checks", "rows"
    }, "plan schema")
    require(plan["schema"] == "hepta.hcsn.native-event-execution-plan.v2", "plan version")
    require(type(plan["identity"]) is str and 1 <= len(plan["identity"]) <= 128, "execution identity")
    require(type(plan["argv"]) is list and 1 <= len(plan["argv"]) <= 32, "argv count")
    require(all(type(arg) is str and 0 < len(arg) <= 4096 and "\0" not in arg for arg in plan["argv"]), "argv values")
    require(Path(plan["argv"][0]).is_absolute() and Path(plan["cwd"]).is_absolute(), "absolute executable/cwd")
    require(type(plan["checks"]) is int and 1 <= plan["checks"] <= 256, "expected checks")
    require(type(plan["rows"]) is int and 0 <= plan["rows"] <= 256, "expected rows")
    require(type(plan["native_schema"]) is str and 1 <= len(plan["native_schema"]) <= 128, "native schema")


def validate_result(returncode, native, plan):
    require(returncode == 0, "qualification child returned nonzero")
    require(type(native) is dict and native.get("schema") == plan["native_schema"], "native result schema")
    require(native.get("passed") is True, "native result refused qualification")
    checks, rows = native.get("checks"), native.get("rows")
    require(type(checks) is list and len(checks) == plan["checks"], "native check count")
    require(all(type(check) is dict and check.get("passed") is True for check in checks), "native failed check")
    require(type(rows) is list and len(rows) == plan["rows"], "native row count")


def execute(plan_path, plan_sha256, output):
    start, cpu_start = time.monotonic_ns(), time.process_time_ns()
    output.mkdir(exist_ok=False)
    report = {
        "schema": "hepta.hcsn.native-event-execution.v2", "status": "failed",
        "optimize": sys.flags.optimize, "child_dispatch_attempts": 0,
        "child_pid": None, "child_returncode": None, "child_completion_known": False,
        "plan_sha256_requested": plan_sha256, "late_errors": [],
    }
    process = None
    validated = False
    terminal_published = False
    try:
        # If this publication fails, no project source, plan or child is run.
        publish(output / "START.json", dict(report))
        require(sys.flags.optimize == 0, "optimized interpreter refused before execution")
        require(os.name == "posix" and hasattr(os, "wait4"), "Unix exact-PID execution profile")
        raw = bounded(plan_path, MAX_CONTROL)
        require(hashlib.sha256(raw).hexdigest() == plan_sha256, "plan pin")
        plan = json.loads(raw)
        validate_plan(plan)
        report["identity"], report["argv"], report["cwd"] = plan["identity"], plan["argv"], plan["cwd"]
        report["source_before"] = snapshot(plan["pins"])
        require(plan["argv"][0] in report["source_before"], "executable must be independently pinned")
        with (output / "stdout.json").open("xb") as out, (output / "stderr.txt").open("xb") as err:
            report["child_dispatch_attempts"] = 1
            process = subprocess.Popen(plan["argv"], cwd=plan["cwd"], stdout=out, stderr=err)
            report["child_pid"] = process.pid
            # No poll()/wait() may reap this PID before wait4 obtains its usage.
            pid, status, usage = os.wait4(process.pid, 0)
            require(pid == process.pid, "owned PID")
            process.returncode = os.waitstatus_to_exitcode(status)
            report.update(child_returncode=process.returncode, child_completion_known=True,
                          child_usage={"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                                       "maxrss_native_units": usage.ru_maxrss})
            for stream in (out, err):
                stream.flush()
                os.fsync(stream.fileno())
        report["source_after"] = snapshot(plan["pins"])
        require(report["source_after"] == report["source_before"], "source changed during child")
        native_raw = bounded(output / "stdout.json", MAX_CONTROL)
        report["stdout_sha256"] = hashlib.sha256(native_raw).hexdigest()
        report["stderr_sha256"] = hashlib.sha256(bounded(output / "stderr.txt", MAX_CONTROL)).hexdigest()
        native = json.loads(native_raw)
        report["native_report_passed"] = native.get("passed") is True if type(native) is dict else False
        validate_result(report["child_returncode"], native, plan)
        validated = True
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        if process is not None and not report["child_completion_known"]:
            try:
                pid, status, usage = os.wait4(process.pid, 0)
                require(pid == process.pid, "owned cleanup PID")
                process.returncode = os.waitstatus_to_exitcode(status)
                report.update(child_returncode=process.returncode, child_completion_known=True,
                              child_usage={"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                                           "maxrss_native_units": usage.ru_maxrss})
            except BaseException:
                report["late_errors"].append(traceback.format_exc())
        report["validation_passed"] = validated
        report["status"] = "passed" if validated and "error" not in report and not report["late_errors"] else "failed"
        report["wall_ns_before_terminal_publication"] = time.monotonic_ns() - start
        report["cpu_ns_before_terminal_publication"] = time.process_time_ns() - cpu_start
        report["cost_scope"] = "exact owned child usage; outer phase excludes final FINISH fsync; caller records complete invocation"
        try:
            # stdout failure also precedes the final durable terminal record.
            print(json.dumps({"validation_passed": validated, "child_completion_known": report["child_completion_known"]}), flush=True)
            publish(output / "FINISH.json", report)
            terminal_published = True
        except BaseException:
            failure = {"schema": "hepta.hcsn.native-event-terminal-failure.v2",
                       "status": "failed", "error": traceback.format_exc(), "last_report": report}
            try:
                publish(output / "TERMINAL_FAILURE.json", failure)
            except BaseException:
                sys.stderr.write(traceback.format_exc())
            sys.stderr.write(failure["error"])
    return 0 if terminal_published and report["status"] == "passed" else 1


def main():
    if len(sys.argv) != 4:
        sys.stderr.write("usage: outer.py plan.json independent-plan-sha256 new-output-directory\n")
        return 2
    return execute(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))


if __name__ == "__main__":
    raise SystemExit(main())
