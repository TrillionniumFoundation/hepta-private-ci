#!/usr/bin/env python3
"""Single-process, one-shot finite Cell budget controls. No fork/exec/model."""
import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import sys
import time
import traceback

ENTRY_MONOTONIC = time.monotonic()
ENTRY_WALL_NS = time.time_ns()
ENTRY_USAGE = resource.getrusage(resource.RUSAGE_SELF)
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 16 * 1024 * 1024

def encode(value):
    from fractions import Fraction
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value

def json_bytes(value):
    return (json.dumps(encode(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")

def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

class Originals:
    def __init__(self, directory):
        self.root = directory
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        fsync_directory(self.root.parent)
        self.files = []
        self.total = 0

    def put(self, name, value):
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("output path")
        data = json_bytes(value)
        if len(data) > MAX_FILE or self.total + len(data) > MAX_TOTAL:
            raise RuntimeError("bounded original-output limit")
        path = self.root.joinpath(*relative.parts)
        new_parent = not path.parent.exists()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if new_parent:
            fsync_directory(self.root)
        if any(part.is_symlink() for part in [path.parent, path]):
            raise RuntimeError("symlink output")
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        fsync_directory(path.parent)
        record = {"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.files.append(record)
        self.total += len(data)
        return record

def source_snapshot(root, manifest):
    answer = []
    for item in manifest["files"]:
        relative = PurePosixPath(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("source path")
        path = root.joinpath(*relative.parts)
        if path.is_symlink() or not path.is_file() or root not in path.resolve().parents:
            raise RuntimeError("source is not a fixed regular file")
        data = path.read_bytes()
        actual = {"path": item["path"], "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if actual != item:
            raise RuntimeError("source pin mismatch: " + item["path"])
        answer.append(actual)
    return answer

def load_exact(root, filename, module_name):
    specification = importlib.util.spec_from_file_location(module_name, root / filename)
    if specification is None or specification.loader is None:
        raise RuntimeError("module loader")
    module = importlib.util.module_from_spec(specification)
    sys.modules[module_name] = module
    specification.loader.exec_module(module)
    return module

def usage():
    value = resource.getrusage(resource.RUSAGE_SELF)
    return {"self_user_seconds": value.ru_utime, "self_system_seconds": value.ru_stime,
            "entry_delta_user_seconds": value.ru_utime - ENTRY_USAGE.ru_utime,
            "entry_delta_system_seconds": value.ru_stime - ENTRY_USAGE.ru_stime,
            "max_rss_kib_linux": value.ru_maxrss,
            "entry_elapsed_wall_seconds": time.monotonic() - ENTRY_MONOTONIC}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.source).resolve(strict=True)
    output = Path(args.output).absolute()
    sink = Originals(output)
    state = {"phase": "preflight", "primary_started": False, "reference_started": False,
             "science_invocations": 0}
    before = None
    manifest = None
    guard_start = None
    libc = None
    prior_alarm = None
    blocked = []
    events = []

    def event(name, **fields):
        row = {"ordinal": len(events) + 1, "event": name,
               "entry_elapsed_seconds": time.monotonic() - ENTRY_MONOTONIC, **fields}
        sink.put("events/%03d.json" % row["ordinal"], row)
        events.append(row)

    def interrupt(signum, frame):
        raise TimeoutError("owned signal " + str(signum))

    def api_guard(name, arguments):
        if name in {"subprocess.Popen", "os.fork", "os.forkpty", "os.posix_spawn",
                    "os.exec", "os.system", "socket.__new__", "socket.connect", "socket.bind"}:
            blocked.append(name)
            raise RuntimeError("disallowed process/network API: " + name)

    try:
        sink.put("START.json", {"entry_wall_ns": ENTRY_WALL_NS, "pid": os.getpid(),
                              "argv": sys.argv, "python": sys.version,
                              "maximum_execution_attempts": 1,
                              "note": "First and only finite execution. Guard-installation prelude is not claimed inside the alarm window."})
        if sys.platform != "linux" or not sys.flags.isolated or not sys.flags.dont_write_bytecode:
            raise RuntimeError("requires Linux Python -I -B")
        if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
            raise RuntimeError("pre-existing wall timer")
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(4, 0, 0, 0, 0) != 0 or libc.prctl(3, 0, 0, 0, 0) != 0:
            raise RuntimeError("non-dumpable entry guard")
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
        for signum in (signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, interrupt)
        guard_start = time.monotonic()
        prior_alarm = signal.setitimer(signal.ITIMER_REAL, 30)
        limits = {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                  "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
                  "file_size": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                  "core": list(resource.getrlimit(resource.RLIMIT_CORE))}
        if limits != {"cpu": [20, 25], "address_space": [268435456, 268435456],
                      "file_size": [MAX_FILE, MAX_FILE], "core": [0, 0]}:
            raise RuntimeError("limit readback")
        manifest_data = (root / "MANIFEST.json").read_bytes()
        if hashlib.sha256(manifest_data).hexdigest() != args.manifest_sha256:
            raise RuntimeError("external manifest pin")
        manifest = json.loads(manifest_data)
        before = source_snapshot(root, manifest)
        python_data = Path(sys.executable).resolve(strict=True).read_bytes()
        sink.put("PROVIDER.json", {"platform": list(os.uname()), "python": sys.version,
                                 "python_executable": str(Path(sys.executable).resolve()),
                                 "python_sha256": hashlib.sha256(python_data).hexdigest(),
                                 "limits": limits, "dumpable": 0,
                                 "alarm_seconds": 30, "pre_guard_elapsed_seconds": guard_start - ENTRY_MONOTONIC,
                                 "pid": os.getpid(), "pgid": os.getpgrp(),
                                 "API_guard_scope": "Python audited launch/socket entry points; not an OS network sandbox."})
        sink.put("SOURCE_BEFORE.json", before)
        sys.addaudithook(api_guard)
        inputs = json.loads((root / "INPUTS.json").read_bytes())
        primary_module = load_exact(root, "primary.py", "cell_budget_primary_frozen")
        assessment_module = load_exact(root, "assessment.py", "cell_budget_assessment_frozen")
        state.update(phase="primary", primary_started=True, science_invocations=1)
        event("primary_begin")
        primary = primary_module.run_primary(inputs, sink.put)
        primary_seal = sink.put("PRIMARY_SEAL.json", primary)
        event("primary_sealed", sha256=primary_seal["sha256"],
              groups=primary["stats"]["groups_completed"])
        state["phase"] = "reference"
        event("reference_import_after_primary_seal", primary_sha256=primary_seal["sha256"])
        reference_module = load_exact(root, "reference.py", "cell_budget_reference_frozen")
        state["reference_started"] = True
        reference = reference_module.run_reference(inputs, sink.put)
        reference_seal = sink.put("REFERENCE_SEAL.json", reference)
        event("reference_sealed", sha256=reference_seal["sha256"],
              fixtures=reference["counts"]["reference_fixtures"])
        state["phase"] = "comparison"
        comparison = assessment_module.assess(inputs, primary, reference)
        sink.put("COMPARISON.json", comparison)
        event("comparison_passed", assertions=comparison["assertions"])
        after = source_snapshot(root, manifest)
        if after != before:
            raise RuntimeError("source changed")
        sink.put("SOURCE_AFTER.json", after)
        if libc.prctl(3, 0, 0, 0, 0) != 0 or resource.getrlimit(resource.RLIMIT_CORE) != (0, 0):
            raise RuntimeError("exit dump guard")
        if blocked:
            raise RuntimeError("unexpected blocked API")
        state["phase"] = "complete"
        final = {"status": "passed", "state": state, "source_unchanged": True,
                 "manifest_sha256": args.manifest_sha256,
                 "counts": {"primary": primary["stats"], "reference": reference["counts"],
                            "comparison_assertions": comparison["assertions"]},
                 "resource_usage": usage(), "guarded_wall_seconds": time.monotonic() - guard_start,
                 "dumpable_exit": 0, "core_limit_exit": [0, 0], "blocked_apis": blocked,
                 "model_runs": 0, "native_runs": 0, "real_users": 0, "network_experiments": 0,
                 "forks_or_child_launches": 0,
                 "count_scope": "Semantic histories, pointwise losses, quota vectors and assertions. Not a count of every Fraction operation or interpreter instruction.",
                 "files_before_final": list(sink.files), "bytes_before_final": sink.total}
        final_record = sink.put("FINAL.json", final)
        print(json.dumps({"status": "passed", "output": str(output), "final": final_record,
                          "counts": final["counts"], "usage": final["resource_usage"]},
                         sort_keys=True), flush=True)
        return 0
    except BaseException as exc:
        failure = {"status": "failed", "state": state, "error_type": type(exc).__name__,
                   "message": str(exc), "traceback": traceback.format_exc(),
                   "resource_usage": usage(), "files_before_failure": list(sink.files),
                   "blocked_apis": blocked, "scientific_retry": False}
        try:
            sink.put("FAILURE.json", failure)
        except BaseException as save_exc:
            print(json.dumps({"failure_save_error": type(save_exc).__name__}), file=sys.stderr, flush=True)
        print(json.dumps({"status": "failed", "phase": state["phase"],
                          "error_type": type(exc).__name__, "message": str(exc)},
                         sort_keys=True), file=sys.stderr, flush=True)
        return 1
    finally:
        if guard_start is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)

if __name__ == "__main__":
    raise SystemExit(main())
