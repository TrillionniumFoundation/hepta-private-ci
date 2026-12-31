#!/usr/bin/env python3
"""Single bounded vector-authoring process; no Core/HIA/native execution.

Linux/POSIX only. The frozen request binds this operator, the unchanged author
source, and the exact Core UTF-8 bytes. No test suite or scientific model runs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

FILE_LIMIT = 1048576
AS_LIMIT = 268435456
CPU_SECONDS = 10
WALL_SECONDS = 15
CLEANUP_SECONDS = 5
CORE_SHA = "10d468740291025b8175175c95c4f0e68c6d2de7947d7e18800eb51730209500"
AUTHOR_SHA = "debdb6f725ad4113e2242dc26064c1149c2b99c39537789581086e6c557459cb"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError("nonfinite_json_constant")))


def bounded_bytes(path, limit=FILE_LIMIT):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("not_a_regular_file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError("file_size_cap")
        return data
    finally:
        os.close(fd)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_new(path, data):
    if len(data) > FILE_LIMIT:
        raise ValueError("receipt_size_cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)


def source_snapshot(paths):
    return {name: identity(bounded_bytes(path)) for name, path in paths.items()}


def reap(pid, receipt):
    got, status, usage = os.wait4(pid, os.WNOHANG)
    if got == 0:
        return False
    receipt["terminal_confirmed"] = True
    receipt["terminal_unknown"] = False
    receipt["terminal_observed_monotonic_ns"] = time.monotonic_ns()
    receipt["wait4_status"] = status
    receipt["exit_code"] = os.waitstatus_to_exitcode(status)
    receipt["child_resource"] = {
        "cpu_user_seconds": usage.ru_utime,
        "cpu_system_seconds": usage.ru_stime,
        "maxrss_KiB": usage.ru_maxrss,
        "source": "wait4",
    }
    return True


def cleanup(pid, receipt):
    state = receipt["cleanup"]
    if pid is None or receipt["terminal_confirmed"]:
        return
    state["attempted"] = True
    try:
        if reap(pid, receipt):
            state["completed"] = True
            state["action"] = "already_exited_reaped"
            return
        # Frozen author source creates no descendants: own child PID only.
        try:
            os.kill(pid, signal.SIGKILL)
            state["kill_sent"] = True
        except ProcessLookupError:
            state["kill_race_no_process"] = True
        until = time.monotonic() + CLEANUP_SECONDS
        while time.monotonic() < until:
            if reap(pid, receipt):
                state["completed"] = True
                state["action"] = "killed_or_exited_reaped"
                return
            time.sleep(0.01)
        state["error"] = "bounded_reap_timeout"
    except BaseException as exc:
        state["error_type"] = type(exc).__name__
        state["error"] = str(exc)
    receipt["terminal_unknown"] = not receipt["terminal_confirmed"]


def child_exec(argv, cwd, cpu, stdout_fd, stderr_fd, limits_fd):
    try:
        null_fd = os.open("/dev/null", os.O_RDONLY)
        os.dup2(null_fd, 0)
        os.dup2(stdout_fd, 1)
        os.dup2(stderr_fd, 2)
        for fd in {null_fd, stdout_fd, stderr_fd}:
            if fd > 2:
                os.close(fd)
        os.setsid()
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
        resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        observed = {
            "schema": "pft.hia-unit-margin.author-child-limits.v1",
            "pid": os.getpid(),
            "process_group": os.getpgrp(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "CORE": list(resource.getrlimit(resource.RLIMIT_CORE)),
            "HOME_preserved": True,
            "pre_exec_setup_completed": True,
        }
        data = canonical(observed)
        with os.fdopen(limits_fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chdir(cwd)
        os.execv(argv[0], argv)
    except BaseException as exc:
        message = canonical({"child_setup_failed": True,
                             "error_type": type(exc).__name__, "error": str(exc)})
        try:
            os.write(2, message[:FILE_LIMIT])
        finally:
            os._exit(126)


def verify_author_outputs(out, receipt):
    limits = strict_json(bounded_bytes(out / "CHILD_LIMITS.private.json"))
    if (limits.get("affinity") != [receipt["selected_cpu"]]
            or limits.get("CPU") != [CPU_SECONDS, CPU_SECONDS]
            or limits.get("AS") != [AS_LIMIT, AS_LIMIT]
            or limits.get("FSIZE") != [FILE_LIMIT, FILE_LIMIT]
            or limits.get("CORE") != [0, 0]
            or limits.get("pre_exec_setup_completed") is not True):
        raise ValueError("observed_limits_mismatch")
    receipt["observed_limits"] = limits
    trace = strict_json(bounded_bytes(out / "author.stdout.json"))
    receipt["author_trace"] = trace
    if (trace.get("status") != "completed"
            or trace.get("oracle_cases_attempted") != 72
            or trace.get("oracle_cases_completed") != 72
            or trace.get("source_and_core_unchanged") is not True):
        raise ValueError("author_not_completed_exactly_72")
    for key in ["Core_interpretations", "HIA_calls", "native_calls", "tests_executed"]:
        if type(trace.get(key)) is not int or trace[key] != 0:
            raise ValueError("unexpected_author_execution_scope")
    for name, expected in [("source", AUTHOR_SHA), ("core", CORE_SHA)]:
        if any(trace.get(name + suffix, {}).get("sha256") != expected
               for suffix in ["_before", "_after"]):
            raise ValueError("author_reported_identity_mismatch")
    generated = out / "generated"
    expected_names = {"UNIT_MARGIN_WORKLOAD_72_V1.json",
                      "VECTOR_AUTHORING_MANIFEST_V1.json"}
    if {path.name for path in generated.iterdir()} != expected_names:
        raise ValueError("generated_roster_mismatch")
    workload_bytes = bounded_bytes(generated / "UNIT_MARGIN_WORKLOAD_72_V1.json")
    manifest = strict_json(bounded_bytes(generated / "VECTOR_AUTHORING_MANIFEST_V1.json"))
    workload = strict_json(workload_bytes)
    if (manifest.get("case_count") != 72
            or manifest.get("workload_identity") != identity(workload_bytes)
            or manifest.get("core_identity", {}).get("sha256") != CORE_SHA
            or manifest.get("author_source_identity", {}).get("sha256") != AUTHOR_SHA
            or manifest.get("qualification_claim") is not None):
        raise ValueError("generated_manifest_mismatch")
    if (workload.get("schema") != "hepta.hia.agent.workload.v1"
            or type(workload.get("cases")) is not list
            or len(workload["cases"]) != 72
            or workload.get("warmup_iterations") != 0
            or workload.get("repetitions") != 1):
        raise ValueError("workload_shape_mismatch")
    receipt["generated_workload"] = identity(workload_bytes)
    receipt["oracle_evaluations_by_operator"] = 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    own_before = resource.getrusage(resource.RUSAGE_SELF)
    receipt = {
        "schema": "pft.hia-unit-margin.author-operator-receipt.v1",
        "status": "started", "child_started": False,
        "terminal_confirmed": False, "terminal_unknown": False,
        "cleanup": {"attempted": False, "completed": False, "kill_sent": False},
        "source_before": None, "source_after": None, "sources_unchanged": None,
        "child_resource": None, "artifacts": [], "errors": [],
        "planned_oracle_cases": 72, "oracle_evaluations_by_operator": 0,
        "Core_interpretations": 0, "HIA_calls": 0, "native_calls": 0,
        "tests_executed": 0, "external_cost": None,
    }
    pid = None
    out = None
    output_owned = False
    paths = None
    launch_ns = None
    open_fds = []
    def terminate_signal(signum, frame):
        raise InterruptedError("operator_signal_" + str(signum))
    signal.signal(signal.SIGTERM, terminate_signal)
    try:
        request_path = Path(args.request).absolute()
        raw = bounded_bytes(request_path)
        if identity(raw)["sha256"] != args.request_sha256:
            raise ValueError("request_identity_mismatch")
        req = strict_json(raw)
        if set(req) != {"schema", "operator", "author", "core", "output",
                        "limits", "scope"}:
            raise ValueError("request_keys_mismatch")
        if req["schema"] != "pft.hia-unit-margin.author-request.v1":
            raise ValueError("request_schema")
        expected_limits = {"cpu_seconds": 10, "wall_seconds": 15,
                           "cleanup_seconds": 5, "address_space_bytes": AS_LIMIT,
                           "file_bytes": FILE_LIMIT, "cpus": 1}
        if (canonical(req["limits"]) != canonical(expected_limits)
                or req["scope"] != "72_oracle_only"):
            raise ValueError("request_scope_or_limits")
        for name in ["operator", "author", "core"]:
            if (type(req[name]) is not dict
                    or set(req[name]) != {"path", "bytes", "sha256"}
                    or type(req[name]["path"]) is not str
                    or type(req[name]["bytes"]) is not int
                    or type(req[name]["sha256"]) is not str):
                raise ValueError("invalid_typed_source_record:" + name)
        paths = {"request": request_path, "operator": Path(__file__).resolve(),
                 "author": Path(req["author"]["path"]), "core": Path(req["core"]["path"])}
        if any(not path.is_absolute() for path in paths.values()):
            raise ValueError("absolute_source_paths_required")
        if str(paths["operator"]) != req["operator"]["path"]:
            raise ValueError("executing_operator_path_mismatch")
        receipt["source_before"] = source_snapshot(paths)
        for name in ["operator", "author", "core"]:
            if receipt["source_before"][name] != {
                    "bytes": req[name]["bytes"], "sha256": req[name]["sha256"]}:
                raise ValueError("frozen_source_identity_mismatch:" + name)
        if req["author"]["sha256"] != AUTHOR_SHA or req["core"]["sha256"] != CORE_SHA:
            raise ValueError("wrong_original_author_or_core")
        if sys.platform != "linux":
            raise ValueError("linux_required_for_limits_and_wait4_units")
        allowed = sorted(os.sched_getaffinity(0))
        if not allowed:
            raise ValueError("no_allowed_cpu")
        receipt["selected_cpu"] = allowed[0]
        os.sched_setaffinity(0, {allowed[0]})
        receipt["operator_affinity"] = sorted(os.sched_getaffinity(0))
        receipt["python"] = {"executable": sys.executable, "version": sys.version}
        out = Path(req["output"])
        if not out.is_absolute():
            raise ValueError("absolute_output_path_required")
        out.mkdir(parents=False, exist_ok=False)
        output_owned = True
        receipt["output_directory_created"] = True
        for name in ["author.stdout.json", "author.stderr.txt", "CHILD_LIMITS.private.json"]:
            open_fds.append(os.open(out / name, os.O_WRONLY | os.O_CREAT |
                                    os.O_EXCL | os.O_NOFOLLOW, 0o600))
        argv = [sys.executable, "-I", "-S", "-B", str(paths["author"]),
                "--core", str(paths["core"]), "--core-sha256", CORE_SHA,
                "--output", str(out / "generated")]
        receipt["argv"] = argv
        launch = time.monotonic()
        launch_ns = time.monotonic_ns()
        pid = os.fork()
        if pid == 0:
            child_exec(argv, str(out), allowed[0], *open_fds)
            os._exit(127)
        receipt["child_started"] = True
        receipt["child_pid"] = pid
        receipt["terminal_unknown"] = True
        for fd in open_fds:
            os.close(fd)
        open_fds = []
        while not reap(pid, receipt):
            if time.monotonic() - launch >= WALL_SECONDS:
                receipt["wall_timeout"] = True
                raise TimeoutError("author_child_wall_limit")
            time.sleep(0.01)
        receipt["child_wall_seconds"] = (
            receipt["terminal_observed_monotonic_ns"] - launch_ns) / 1e9
        if receipt["exit_code"] != 0:
            raise RuntimeError("author_child_nonzero_exit")
        verify_author_outputs(out, receipt)
        receipt["status"] = "completed"
    except BaseException as exc:
        receipt["status"] = "failed"
        receipt["errors"].append({"phase": "operator",
                                  "type": type(exc).__name__, "message": str(exc)})
        receipt["traceback"] = traceback.format_exc(limit=12)
    finally:
        for fd in open_fds:
            try:
                os.close(fd)
            except OSError:
                pass
        cleanup(pid, receipt)
        if launch_ns is not None and receipt["terminal_confirmed"]:
            receipt["child_wall_seconds"] = (
                receipt["terminal_observed_monotonic_ns"] - launch_ns) / 1e9
        if receipt["child_started"] and not receipt["terminal_confirmed"]:
            receipt["status"] = "failed"
            receipt["terminal_unknown"] = True
        if paths is not None:
            try:
                receipt["source_after"] = source_snapshot(paths)
                receipt["sources_unchanged"] = (
                    receipt["source_before"] == receipt["source_after"])
                if receipt["sources_unchanged"] is not True:
                    receipt["status"] = "failed"
            except BaseException as exc:
                receipt["status"] = "failed"
                receipt["errors"].append({"phase": "source_after",
                                          "type": type(exc).__name__, "message": str(exc)})
        if output_owned:
            for name in ["author.stdout.json", "author.stderr.txt",
                         "CHILD_LIMITS.private.json",
                         "generated/UNIT_MARGIN_WORKLOAD_72_V1.json",
                         "generated/VECTOR_AUTHORING_MANIFEST_V1.json"]:
                try:
                    path = out / name
                    if path.exists():
                        data = bounded_bytes(path)
                        receipt["artifacts"].append({"path": name, **identity(data)})
                        field = {"author.stdout.json": "author_trace",
                                 "CHILD_LIMITS.private.json": "observed_limits"}.get(name)
                        if field is not None and field not in receipt:
                            try:
                                receipt[field] = strict_json(data)
                            except BaseException as exc:
                                receipt.setdefault("partial_json_read_errors", []).append(
                                    {"path": name, "type": type(exc).__name__,
                                     "message": str(exc)})
                except BaseException as exc:
                    receipt["status"] = "failed"
                    receipt["errors"].append({"phase": "artifact",
                                              "path": name, "type": type(exc).__name__,
                                              "message": str(exc)})
        own_after = resource.getrusage(resource.RUSAGE_SELF)
        receipt["operator_resource"] = {
            "wall_seconds": time.monotonic() - started,
            "cpu_user_seconds": own_after.ru_utime - own_before.ru_utime,
            "cpu_system_seconds": own_after.ru_stime - own_before.ru_stime,
            "maxrss_KiB": own_after.ru_maxrss,
            "child_resources_separate": True,
            "measurement_end": "before final receipt serialization/write",
            "wall_limit_scope": "child only; bounded cleanup up to 5s; local metadata outside",
        }
        if output_owned:
            try:
                write_new(out / "OPERATOR.private.json", canonical(receipt))
            except BaseException as exc:
                receipt["status"] = "failed"
                receipt["errors"].append({"phase": "receipt_write",
                                          "type": type(exc).__name__, "message": str(exc)})
        # Always return full receipt on stdout, including receipt-file I/O failure.
        sys.stdout.buffer.write(canonical(receipt))
        sys.stdout.buffer.flush()
    return 0 if receipt["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
