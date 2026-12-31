"""Own one bounded local readonly-audit child; no retry and no unbounded reap."""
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

CAP = 262144


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def read_json(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_pin(path, expected=None, cap=CAP):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("source_read_cap")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if stamp(before) != stamp(after) or stamp(after) != stamp(Path(path).lstat()):
        raise ValueError("source_changed_during_read")
    record = identity(raw)
    if expected is not None and record != expected:
        raise ValueError("source_identity_mismatch")
    return raw


def write_once(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if len(raw) > 4*1024**2:
        raise ValueError("operator_receipt_cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(raw)


def child_profile(cpu):
    os.sched_setaffinity(0, {cpu})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    started, self_cpu = time.monotonic(), time.process_time()
    previous_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    out = Path(args.out)
    out.mkdir(parents=False, exist_ok=False)
    result = {"schema": "pft.pythia.v3.independent_array_audit.operator.v1", "status": "running",
        "process_start_attempted": 0, "process_started": 0, "automatic_retry": False,
        "terminal_received": False, "terminal_unknown": False, "child_exit_code": None,
        "timeout": False, "term_attempted": 0, "kill_attempted": 0, "wait4_polls": 0,
        "wait4_usage": None, "whole_child_wall_seconds": None, "whole_child_cpu_seconds": None,
        "errors_private": [], "source_after_errors_private": [], "source_unchanged": False,
        "requested_resources": {"affinity_cpus": 1, "nice": 15, "address_space_bytes": 512*1024**2,
            "cpu_soft_seconds": 90, "cpu_hard_seconds": 95, "file_bytes": 8*1024**2,
            "open_files": 64, "outer_seconds": 120, "term_grace_seconds": 2, "kill_grace_seconds": 3},
        "scope": "new local readonly audit; no model, cloud, old tests, or scientific replay",
        "cost_scope": "wait4 is owned audit child; self CPU is disjoint; child main costs are nested and must not be added",
        "address_space_limit_is_not_rss_quota": True, "cgroup_quota_claimed": False}
    bindings, process, child_start = {}, None, None
    def capture(error, stage):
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
            result["wait4_usage"] = {"cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
                "peak_rss_kib": usage.ru_maxrss}
            result["whole_child_cpu_seconds"] = usage.ru_utime+usage.ru_stime
            result["whole_child_wall_seconds"] = time.monotonic()-child_start
            return True
        return False
    def wait_bounded(seconds):
        deadline = time.monotonic()+seconds
        while True:
            if poll():
                return True
            left = deadline-time.monotonic()
            if left <= 0:
                return False
            time.sleep(min(0.05, left))
    def send_group(sig, key):
        result[key] += 1
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            result.setdefault("process_group_missing_at_signal", []).append(sig)
    try:
        freeze_path = Path(args.freeze)
        freeze_raw = read_pin(freeze_path)
        if identity(freeze_raw)["sha256"] != args.freeze_sha256:
            raise ValueError("freeze_identity")
        bindings[str(freeze_path)] = identity(freeze_raw)
        freeze = read_json(freeze_raw)
        root = Path(freeze["source_root"])
        if freeze["schema"] != "pft.pythia.v3.independent_array_audit.freeze.v1" or not root.is_absolute():
            raise ValueError("freeze_schema")
        if Path(__file__).resolve() != (root/"operator_audit.py").resolve():
            raise ValueError("operator_executing_path")
        expected = {"audit_v3.py", "f32_exact.py", "npz_reader.py", "small_controls.py",
                    "operator_audit.py", "THEORY_ZH.md", "PROTOCOL_V1_ZH.md", "REQUEST.private.json"}
        if set(freeze["files"]) != expected:
            raise ValueError("freeze_source_roster")
        for name, value in freeze["files"].items():
            path = root/name
            read_pin(path, value)
            bindings[str(path)] = value
        result["source_before_private"] = bindings.copy()
        result["freeze_identity"] = identity(freeze_raw)
        request = read_json(read_pin(root/"REQUEST.private.json", freeze["files"]["REQUEST.private.json"]))
        if (request["original_model_executions_authorized"] != 0 or request["mode"] != "read_only_existing_v3"
                or not out.is_absolute() or str(out) != request["output_directory"]):
            raise ValueError("request_scope")
        cpu = min(os.sched_getaffinity(0))
        result["chosen_cpu"] = cpu
        argv = [sys.executable, "-I", "-B", str(root/"audit_v3.py"), "--freeze", str(freeze_path),
                "--freeze-sha256", args.freeze_sha256, "--freeze-bytes", str(len(freeze_raw)), "--out", str(out/"audit")]
        result["argv_private"] = argv
        with (out/"stdout.log").open("xb") as stdout, (out/"stderr.log").open("xb") as stderr:
            child_start = time.monotonic()
            result["process_start_attempted"] += 1
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                cwd=root, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"}, close_fds=True,
                start_new_session=True, preexec_fn=lambda: child_profile(cpu))
            result["process_started"] += 1
            result["owned_pid_private"] = process.pid
            if not wait_bounded(120):
                result["timeout"] = True
                send_group(signal.SIGTERM, "term_attempted")
                if not wait_bounded(2):
                    send_group(signal.SIGKILL, "kill_attempted")
                    wait_bounded(3)
        if result["terminal_received"]:
            result["status"] = "child_exited"
        else:
            result["status"] = "terminal_unknown"
            result["terminal_unknown"] = True
    except BaseException as error:
        capture(error, "launch_or_wait")
        result["status"] = "failed"
    finally:
        if process is not None and not result["terminal_received"]:
            try:
                if result["kill_attempted"] == 0:
                    if not poll():
                        send_group(signal.SIGKILL, "kill_attempted")
                        wait_bounded(3)
                else:
                    poll()
            except BaseException as error:
                capture(error, "bounded_cleanup")
            result["terminal_unknown"] = not result["terminal_received"]
            if result["terminal_unknown"]:
                result["status"] = "terminal_unknown"
        after = {}
        for path, value in bindings.items():
            try:
                after[path] = identity(read_pin(path, value))
            except BaseException as error:
                result["source_after_errors_private"].append({"path": path, "type": type(error).__name__, "message": str(error)})
        result["source_after_private"] = after
        result["source_unchanged"] = bool(bindings) and bindings == after and not result["source_after_errors_private"]
        result["output_files"] = {}
        for relative in ("stdout.log", "stderr.log", "audit/V3_ARRAY_AUDIT_PRIVATE.json", "audit/V3_ARRAY_AUDIT_PUBLIC.json"):
            path = out/relative
            if path.exists():
                try:
                    result["output_files"][relative] = identity(read_pin(path, cap=8*1024**2))
                except BaseException as error:
                    capture(error, "output_identity")
        if result["terminal_received"] and result["child_exit_code"] == 0 and result["source_unchanged"] and not result["errors_private"]:
            try:
                audit = read_json(read_pin(out/"audit/V3_ARRAY_AUDIT_PRIVATE.json",
                    result["output_files"]["audit/V3_ARRAY_AUDIT_PRIVATE.json"], 4*1024**2))
                if audit["status"] == "passed" and audit["source_and_inputs_unchanged_after"] is True:
                    result["status"] = "completed_passed"
                else:
                    result["status"] = "audit_failed"
            except BaseException as error:
                capture(error, "result_parse")
                result["status"] = "failed"
        elif not result["terminal_unknown"]:
            result["status"] = "failed"
        current = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["reaped_children_usage_delta"] = {"cpu_user_seconds": current.ru_utime-previous_children.ru_utime,
            "cpu_system_seconds": current.ru_stime-previous_children.ru_stime,
            "scope": "includes any failed pre-exec child; not silently zero when Popen raises"}
        result["operator_self_cpu_seconds_before_receipt"] = time.process_time()-self_cpu
        result["operator_wall_seconds_before_receipt"] = time.monotonic()-started
        result["operator_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        receipt = write_once(out/"ARRAY_AUDIT_OPERATOR.private.json", result)
        print(json.dumps({"status": result["status"], "receipt": receipt,
                          "terminal_unknown": result["terminal_unknown"]}, sort_keys=True))
    return 0 if result["status"] == "completed_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

