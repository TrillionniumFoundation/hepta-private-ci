"""Own one bounded capsule or new-control child; immutable requests, no retries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

NAMES = {"prepare_operator.py", "prep_common.py", "prepare_capsule.py", "capsule_controls.py",
         "f32_exact.py", "npz_reader.py"}
RESOURCES = {"affinity_cpus": 1, "nice_at_least": 15, "address_space_bytes": 512*1024**2,
             "cpu_soft_seconds": 50, "cpu_hard_seconds": 55, "file_bytes": 4*1024**2,
             "open_files": 64, "outer_child_seconds": 60, "term_grace_seconds": 2,
             "kill_grace_seconds": 3, "automatic_retry": False}


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def strict_json(raw):
    def pairs(items):
        value = {}
        for key, child in items:
            require(key not in value, "DUPLICATE_JSON_KEY")
            value[key] = child
        return value
    def constant(_):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def read_file(path, trace, expected=None, cap=1024**2):
    path = Path(path)
    require(path.is_absolute(), "ABSOLUTE_FILE")
    trace["file_reads_attempted"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "FILE_TYPE_OR_CAP")
        raw = stream.read(cap+1)
        trace["file_bytes_returned"] += len(raw)
        require(len(raw) <= cap, "READ_CAP")
        after = os.fstat(stream.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(stamp(before) == stamp(after) == stamp(path.lstat()), "FILE_CHANGED_DURING_READ")
    observed = identity(raw)
    trace["file_hashes_completed"] += 1
    require(expected is None or observed == expected, "FILE_IDENTITY")
    trace["file_reads_completed"] += 1
    return raw


def write_once(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    require(len(raw) <= 1024**2, "OPERATOR_RECEIPT_CAP")
    with Path(path).open("xb") as stream:
        require(stream.write(raw) == len(raw), "OPERATOR_SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def child_profile(cpu):
    os.sched_setaffinity(0, {cpu})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    for name, bounds in ((resource.RLIMIT_AS, (512*1024**2,)*2), (resource.RLIMIT_CPU, (50, 55)),
                         (resource.RLIMIT_FSIZE, (4*1024**2,)*2), (resource.RLIMIT_NOFILE, (64, 64)),
                         (resource.RLIMIT_CORE, (0, 0))):
        previous = resource.getrlimit(name)
        def smaller(old, new):
            return new if old == resource.RLIM_INFINITY else min(old, new)
        hard = smaller(previous[1], bounds[1])
        soft = min(smaller(previous[0], bounds[0]), hard)
        resource.setrlimit(name, (soft, hard))
    os.umask(0o077)


def main():
    parser = argparse.ArgumentParser()
    for name in ("request", "request-sha256", "freeze", "freeze-sha256", "out"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    started, self_cpu = time.monotonic(), time.process_time()
    child_usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    out = Path(args.out)
    out.mkdir(parents=False, exist_ok=False)
    result = {"schema": "pft.kl.preparation-operator.v1", "status": "running", "mode": None,
              "requested_resources": RESOURCES, "process_start_attempted": 0, "process_started": 0,
              "terminal_received": False, "terminal_unknown": False, "child_exit_code": None,
              "timeout": False, "term_attempted": 0, "kill_attempted": 0, "wait4_polls": 0,
              "wait4_usage": None, "whole_child_cpu_seconds": None, "whole_child_wall_seconds": None,
              "errors_private": [], "after_errors_private": [], "source_unchanged": False,
              "io": {"file_reads_attempted": 0, "file_reads_completed": 0,
                     "file_bytes_returned": 0, "file_hashes_completed": 0},
              "scientific_forward_or_model_execution": False, "automatic_retry": False,
              "cost_scope": "owned child includes its explicitly bounded CLI-control descendant if qualification; nested times are not additive",
              "cgroup_quota_claimed": False, "address_space_limit_is_not_rss_quota": True}
    bindings, process, child_start = {}, None, None
    def error_record(error, stage):
        result["errors_private"].append({"stage": stage, "type": type(error).__name__,
                                        "message": str(error), "traceback": traceback.format_exc()})
    def poll():
        if process is None or result["terminal_received"]:
            return result["terminal_received"]
        result["wait4_polls"] += 1
        pid, status, usage = os.wait4(process.pid, os.WNOHANG)
        if pid:
            process.returncode = os.waitstatus_to_exitcode(status)
            result["terminal_received"] = True
            result["child_exit_code"] = process.returncode
            result["wait4_usage"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                                    "peak_rss_kib": usage.ru_maxrss}
            result["whole_child_cpu_seconds"] = usage.ru_utime+usage.ru_stime
            result["whole_child_wall_seconds"] = time.monotonic()-child_start
            return True
        return False
    def wait_bounded(seconds):
        end = time.monotonic()+seconds
        while True:
            if poll():
                return True
            left = end-time.monotonic()
            if left <= 0:
                return False
            time.sleep(min(0.05, left))
    def signal_group(sig, key):
        result[key] += 1
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            result.setdefault("group_missing_at_signal", []).append(sig)
    try:
        root = Path(__file__).resolve().parent
        freeze_raw = read_file(args.freeze, result["io"])
        require(identity(freeze_raw)["sha256"] == args.freeze_sha256, "FREEZE_SHA")
        bindings[args.freeze] = identity(freeze_raw)
        freeze = strict_json(freeze_raw)
        require(type(freeze) is dict and set(freeze) == {"schema", "status", "files", "protocol"}, "FREEZE_KEYS")
        require(freeze["schema"] == "pft.kl.preparation-source-freeze.v1" and
                freeze["status"] == "FROZEN_FOR_UNIQUE_QUALIFICATION_AND_PREPARATION" and
                set(freeze["files"]) == NAMES, "FREEZE_SCOPE")
        for name, pin in freeze["files"].items():
            require(type(pin) is dict and set(pin) == {"bytes", "sha256"}, "SOURCE_PIN_KEYS")
            path = str(root/name)
            read_file(path, result["io"], pin)
            bindings[path] = pin
        request_raw = read_file(args.request, result["io"])
        require(identity(request_raw)["sha256"] == args.request_sha256, "REQUEST_SHA")
        bindings[args.request] = identity(request_raw)
        request = strict_json(request_raw)
        require(type(request) is dict and set(request) == {"schema", "mode", "source_freeze_sha256",
                "child_request", "output_directory", "resources"}, "OPERATOR_REQUEST_KEYS")
        require(request["schema"] == "pft.kl.preparation-operator-request.v1" and
                request["mode"] in ("qualification", "capsule") and
                request["source_freeze_sha256"] == args.freeze_sha256 and
                request["output_directory"] == str(out) and out.is_absolute() and
                json.dumps(request["resources"], sort_keys=True) == json.dumps(RESOURCES, sort_keys=True), "OPERATOR_REQUEST_SCOPE")
        result["mode"] = request["mode"]
        child_pin = request["child_request"]
        require(type(child_pin) is dict and set(child_pin) == {"path", "bytes", "sha256"}, "CHILD_REQUEST_PIN_KEYS")
        child_raw = read_file(child_pin["path"], result["io"], {k: child_pin[k] for k in ("bytes", "sha256")})
        bindings[child_pin["path"]] = identity(child_raw)
        child_request = strict_json(child_raw)
        require(child_request["source_freeze_sha256"] == args.freeze_sha256, "CHILD_REQUEST_FREEZE")
        expected_schema = ("pft.kl.capsule-controls-request.v1" if request["mode"] == "qualification"
                           else "pft.kl.preparation-request.v1")
        require(child_request["schema"] == expected_schema, "CHILD_REQUEST_SCHEMA")
        result["source_before_private"] = bindings.copy()
        result["freeze_identity"] = identity(freeze_raw)
        result["request_identity"] = identity(request_raw)
        chosen_cpu = min(os.sched_getaffinity(0))
        result["chosen_cpu"] = chosen_cpu
        entry = "capsule_controls.py" if request["mode"] == "qualification" else "prepare_capsule.py"
        argv = [sys.executable, "-I", "-B", str(root/entry), "--request", child_pin["path"],
                "--request-sha256", child_pin["sha256"], "--freeze", args.freeze,
                "--freeze-sha256", args.freeze_sha256, "--out", str(out/"child")]
        result["argv_private"] = argv
        with (out/"stdout.log").open("xb") as stdout, (out/"stderr.log").open("xb") as stderr:
            child_start = time.monotonic()
            result["process_start_attempted"] += 1
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                cwd=root, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"}, close_fds=True,
                start_new_session=True, preexec_fn=lambda: child_profile(chosen_cpu))
            result["process_started"] += 1
            result["pid_private"] = process.pid
            if not wait_bounded(60):
                result["timeout"] = True
                signal_group(signal.SIGTERM, "term_attempted")
                if not wait_bounded(2):
                    signal_group(signal.SIGKILL, "kill_attempted")
                    wait_bounded(3)
        result["status"] = "child_exited" if result["terminal_received"] else "terminal_unknown"
    except BaseException as error:
        error_record(error, "admission_launch_or_wait")
        result["status"] = "failed"
    finally:
        if process is not None and not result["terminal_received"]:
            try:
                if result["kill_attempted"] == 0 and not poll():
                    signal_group(signal.SIGKILL, "kill_attempted")
                    wait_bounded(3)
                else:
                    poll()
            except BaseException as error:
                error_record(error, "bounded_cleanup")
            result["terminal_unknown"] = not result["terminal_received"]
            if result["terminal_unknown"]:
                result["status"] = "terminal_unknown"
        after = {}
        for path, pin in bindings.items():
            try:
                after[path] = identity(read_file(path, result["io"], pin))
            except BaseException as error:
                result["after_errors_private"].append({"path": path, "type": type(error).__name__, "message": str(error)})
        result["source_after_private"] = after
        result["source_unchanged"] = bool(bindings) and after == bindings and not result["after_errors_private"]
        result["output_files"] = {}
        names = ["stdout.log", "stderr.log", "child/PREPARATION_RESULT.private.json",
                 "child/CAPSULE_DATA.bin", "child/CAPSULE.json", "child/CONTROLS.private.json",
                 "child/INVALID_REQUEST.json", "child/invalid_cli.stdout.log", "child/invalid_cli.stderr.log",
                 "child/invalid_cli/PREPARATION_RESULT.private.json"]
        for relative in names:
            path = out/relative
            if path.exists():
                try:
                    result["output_files"][relative] = identity(read_file(path, result["io"], cap=4*1024**2))
                except BaseException as error:
                    error_record(error, "output_identity_"+relative)
        good_terminal = (result["terminal_received"] and result["child_exit_code"] == 0 and
                         not result["timeout"] and result["source_unchanged"] and not result["errors_private"])
        if good_terminal:
            try:
                relative = ("child/CONTROLS.private.json" if result["mode"] == "qualification"
                            else "child/PREPARATION_RESULT.private.json")
                observed = strict_json(read_file(out/relative, result["io"], result["output_files"][relative]))
                require(observed["completed"] is True and observed["cleanup_errors"] == [] and
                        observed["source_before"] == observed["source_after"] == freeze["files"] and
                        observed["model_loads"] == observed["forwards"] == 0, "CHILD_RESULT_BINDING")
                if result["mode"] == "qualification":
                    require(observed["status"] == "passed" and len(observed["groups"]) == observed["groups_passed"] == 8
                            and len(observed["assertions"]) == 48 and all(a["passed"] for a in observed["assertions"])
                            and observed["original_npz_decodes"] == 0, "QUALIFICATION_PASS_GATE")
                else:
                    require(observed["status"] == "completed" and
                            observed["all_successfully_read_input_pins_after_matched"] is True and
                            observed["capsule_work"]["npz_archives_completed"] == 4 and
                            observed["capsule_work"]["npy_members_completed"] == 12, "CAPSULE_COMPLETE_GATE")
                    for item in observed["outputs"]:
                        require(result["output_files"]["child/"+item["path"]] ==
                                {k: item[k] for k in ("bytes", "sha256")}, "CAPSULE_OUTPUT_BINDING")
                result["status"] = "completed_passed"
            except BaseException as error:
                error_record(error, "result_parse_or_gate")
                result["status"] = "failed"
        elif not result["terminal_unknown"]:
            result["status"] = "failed"
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["reaped_children_usage_delta"] = {
            "user_seconds": usage.ru_utime-child_usage_before.ru_utime,
            "system_seconds": usage.ru_stime-child_usage_before.ru_stime,
            "scope": "also retains any reaped failed pre-exec child; no attribution to unknown live work"}
        result["operator_self_cpu_seconds_before_receipt"] = time.process_time()-self_cpu
        result["operator_wall_seconds_before_receipt"] = time.monotonic()-started
        result["operator_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        receipt = write_once(out/"PREPARATION_OPERATOR.private.json", result)
        print(json.dumps({"status": result["status"], "receipt": receipt,
                          "terminal_unknown": result["terminal_unknown"]}, sort_keys=True))
    return 0 if result["status"] == "completed_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
