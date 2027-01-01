"""Bounded source-pinned entry for the independent 41 exact-verifier controls."""
import argparse
import hashlib
import json
import os
import resource
import signal
import sys
import time
import types


def bootstrap_helper(path, sha):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        raw = os.read(fd, 65537)
    finally:
        os.close(fd)
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("BOOTSTRAP_HELPER_PIN")
    module = types.ModuleType("pft_controls_io")
    module.__file__ = path
    sys.modules[module.__name__] = module
    exec(compile(raw, path, "exec"), module.__dict__)
    return module


def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    for name in ("helper", "core", "binding", "qualification"):
        parser.add_argument("--" + name, required=True)
        parser.add_argument("--" + name + "-sha256", required=True)
    for name in ("runner-sha256", "output", "run-id"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if not 1 <= len(args.run_id) <= 128 or any(
            c not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for c in args.run_id):
        raise ValueError("RUN_ID_FORMAT")
    io = bootstrap_helper(args.helper, args.helper_sha256)
    resources = io.enforce_limits("generic")
    directory = io.make_output(args.output, args.run_id)
    events = os.open("EVENTS.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL
                     | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=directory)
    files = {}
    event_count = 0
    result = {"schema": "pft.exact-controls-owned-worker.v1", "run_id": args.run_id,
              "status": "STARTED", "pid": os.getpid(), "ppid": os.getppid(),
              "resources": resources, "source_bookends_verified": False,
              "qualification_attempts": 0, "qualification_returns": 0}

    def emit(payload):
        nonlocal event_count
        event_count += 1
        if event_count > 100:
            raise ValueError("EVENT_COUNT_LIMIT")
        raw = io.encode({"sequence": event_count, "elapsed_seconds": time.monotonic() - start,
                         "payload": payload})
        if len(raw) > 32768:
            raise ValueError("EVENT_LINE_LIMIT")
        io.write_all(events, raw)
        os.fsync(events)

    def take(label, path, sha):
        raw, identity = io.read_pinned(path, sha, 65536)
        files[label] = {"path": path, "sha256": sha, "cap": 65536, "identity": identity}
        return raw

    try:
        io.put_once(directory, "STARTED.json", io.encode(result))
        emit({"event": "SOURCE_PINNING_STARTED"})
        take("helper", args.helper, args.helper_sha256)
        take("runner", os.path.abspath(__file__), args.runner_sha256)
        core = io.load_module("pft_controls_exact_core",
                              take("core", args.core, args.core_sha256), args.core)
        binding = io.load_module("pft_controls_binding",
                                 take("binding", args.binding, args.binding_sha256), args.binding)
        qualification = io.load_module("pft_controls_qualification",
                                       take("qualification", args.qualification,
                                            args.qualification_sha256), args.qualification)
        result["qualification_attempts"] += 1
        controls = qualification.run_controls(core, binding, emit)
        result["qualification_returns"] += 1
        if controls["status"] != "PASSED" or controls["counts"]["cases_passed"] != 41:
            raise ValueError("QUALIFICATION_FIXED_TERMINAL")
        io.put_once(directory, "QUALIFICATION.json", io.encode(controls))
        result["counts"] = controls["counts"]
        result["status"] = "PASSED_41_FINITE_CONTROLS"
    except Exception as error:
        result["status"] = "NOT_VERIFIED"
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1000]}
    finally:
        signal.alarm(10)
        try:
            for label, item in files.items():
                _raw, identity = io.read_pinned(item["path"], item["sha256"], item["cap"])
                if identity != item["identity"]:
                    raise ValueError("BOOKEND_IDENTITY_CHANGED_" + label)
            result["source_bookends_verified"] = len(files) == 5
            emit({"event": "SOURCE_BOOKENDS_CHECKED"})
        except Exception as error:
            result["status"] = "NOT_VERIFIED"
            result["bookend_error"] = {"type": type(error).__name__, "message": str(error)[:1000]}
        result["pinned_files"] = files
        result["event_count_before_terminal"] = event_count
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result["cost_to_result_assembly"] = {
            "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
            "peak_rss_kib": usage.ru_maxrss, "wall_seconds": time.monotonic() - start,
            "final_result_write_and_process_exit_excluded": True}
        try:
            io.put_once(directory, "RESULT.json", io.encode(result))
            emit({"event": "TERMINAL_RESULT_FSYNCED", "status": result["status"]})
            os.fsync(directory)
        finally:
            os.close(events)
            os.close(directory)
            signal.alarm(0)
    ok = result["status"] == "PASSED_41_FINITE_CONTROLS" and result["source_bookends_verified"]
    print(json.dumps({"run_id": args.run_id, "status": result["status"],
                      "source_bookends_verified": result["source_bookends_verified"]}, sort_keys=True))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
