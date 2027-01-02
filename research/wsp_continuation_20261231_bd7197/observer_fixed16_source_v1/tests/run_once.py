#!/usr/bin/env python3
"""One admitted local mock regression. Source-only until Root supplies admission."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

SCHEMA = "hepta.symmetry-readback.fixed-regression-result.v1"
MAX_FILE = 1 << 20
MAX_OUTPUT = 1 << 20
MAX_FILES = 64
MAX_RECORDS = 40
CASE_COUNT = 16
_STARTED = time.monotonic()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(body):
    return hashlib.sha256(body).hexdigest()


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_regular(path, limit=MAX_FILE):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "INPUT_KIND_SIZE")
        parts, size = [], 0
        while size <= limit:
            chunk = os.read(fd, min(65536, limit + 1 - size))
            if not chunk:
                break
            parts.append(chunk)
            size += len(chunk)
        after = os.fstat(fd)
        need(size <= limit and (before.st_dev, before.st_ino, before.st_size,
                               before.st_mtime_ns, before.st_ctime_ns)
             == (after.st_dev, after.st_ino, after.st_size,
                 after.st_mtime_ns, after.st_ctime_ns), "INPUT_CHANGED")
        return b"".join(parts)
    finally:
        os.close(fd)


def write_new(path, value):
    body = canonical(value) + b"\n"
    need(len(body) <= MAX_FILE, "OUTPUT_FILE_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(body)
        while view:
            count = os.write(fd, view)
            need(count > 0, "OUTPUT_SHORT_WRITE")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(body), "sha256": sha(body)}


def directory_sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def inventory(root):
    total, regular_count, directory_count = 0, 0, 0
    for base, dirs, files in os.walk(root, followlinks=False):
        directory_count += 1
        need(directory_count <= 64, "OUTPUT_DIRECTORY_CAP")
        for name in dirs:
            need(stat.S_ISDIR(os.lstat(Path(base) / name).st_mode), "OUTPUT_DIRECTORY_KIND")
        for name in files:
            item = os.lstat(Path(base) / name)
            need(stat.S_ISREG(item.st_mode) and item.st_nlink == 1, "OUTPUT_REGULAR_ONLY")
            regular_count += 1
            total += item.st_size
            need(regular_count <= MAX_FILES and item.st_size <= MAX_FILE
                 and total <= MAX_OUTPUT, "OUTPUT_TREE_CAP")
    return {"files": regular_count, "bytes": total, "directories": directory_count}


def verify_freeze(root, freeze):
    files = freeze["files"]
    need(type(files) is list and 1 <= len(files) <= 24, "FREEZE_COUNT")
    seen, total = set(), 0
    for entry in files:
        name = entry["path"]
        need(type(name) is str and not name.startswith("/")
             and all(p not in ("", ".", "..") for p in name.split("/"))
             and name not in seen, "FREEZE_PATH")
        seen.add(name)
        raw = read_regular(root / name)
        need(type(entry["bytes"]) is int and len(raw) == entry["bytes"]
             and sha(raw) == entry["sha256"], "FROZEN_SOURCE_MISMATCH")
        total += len(raw)
    need(total <= 512 << 10, "TOTAL_SOURCE_CAP")
    required = {"baseline/hepta_colab.py", "baseline/official_contents.py",
                "baseline/stage_upload_diagnostics.py", "patched/hepta_colab.py",
                "patched/stage_readback_diagnostics.py", "tests/FIXED_CASES.json",
                "tests/finite_regression.py", "tests/run_once.py"}
    need(required <= seen, "FREEZE_REQUIRED")
    return {"files": len(files), "bytes": total}


def verify_runtime(binding):
    need(binding["schema"] == "hepta.offline-component.python-binding.v1"
         and binding["python_executable"] == sys.executable
         and binding["python_real_path"] == str(Path(sys.executable).resolve())
         and binding["version_info"] == list(sys.version_info[:3]), "RUNTIME_IDENTITY")
    entries = binding["runtime_key_files"]
    need(type(entries) is list and 1 <= len(entries) <= 64, "RUNTIME_COUNT")
    actual, total = [], 0
    for row in entries:
        raw = read_regular(row["path"], 64 << 20)
        need(type(row["bytes"]) is int and len(raw) == row["bytes"]
             and sha(raw) == row["sha256"], "RUNTIME_KEY_IDENTITY")
        total += len(raw)
        need(total <= 128 << 20, "RUNTIME_TOTAL_BYTES_CAP")
        actual.append((row["path"], row["bytes"], row["sha256"]))
    need(any(row[0] == binding["python_real_path"] for row in actual),
         "REGULAR_INTERPRETER_BOUND")
    return actual


def install_limits():
    def immediate_exit(signum, frame):
        os._exit(124 if signum == signal.SIGALRM else 152)
    signal.signal(signal.SIGALRM, immediate_exit)
    signal.signal(signal.SIGXCPU, immediate_exit)
    remaining = 9.0 - (time.monotonic() - _STARTED)
    need(remaining > 0, "STARTUP_DEADLINE")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), "CPU_AFFINITY_EMPTY")
    os.sched_setaffinity(0, {min(allowed)})
    os.nice(15)


def no_network_or_children(event, args):
    if (event.startswith("socket.") or event.startswith("subprocess.")
            or event in ("os.system", "os.fork", "os.forkpty", "os.posix_spawn",
                         "os.posix_spawnp", "os.exec", "os.spawn")):
        raise RuntimeError("FORBIDDEN_NETWORK_OR_CHILD_PROCESS")
    if event == "import":
        name = args[0]
        root = name.split(".", 1)[0]
        if root in ("numpy", "torch", "requests", "colab_cli",
                    "hia_agent_service", "hia", "hepta"):
            module = sys.modules.get(name)
            if getattr(module, "__fixture_only__", False) is not True:
                raise RuntimeError("FORBIDDEN_REAL_EXTERNAL_MODULE")


def main():
    install_limits()
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode is True,
         "ISOLATED_NO_BYTECODE_REQUIRED")
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--root-admission", required=True)
    args = parser.parse_args()
    root = Path(args.root)
    need(root.is_absolute(), "ROOT_ABSOLUTE")
    raw_freeze = read_regular(root / "SOURCE_FREEZE.json")
    need(sha(raw_freeze) == args.source_freeze_sha256, "SOURCE_FREEZE_IDENTITY")
    freeze = json.loads(raw_freeze)
    need(freeze["schema"] == "hepta.symmetry-readback.source-freeze.v1"
         and freeze["fixture_execution_before_freeze"] == 0, "FREEZE_SCHEMA")
    before = verify_freeze(root, freeze)
    admission_raw = read_regular(args.root_admission)
    admission = json.loads(admission_raw)
    need(admission["schema"] == "hepta.symmetry-readback.local-root-admission.v1"
         and admission["source_freeze_sha256"] == args.source_freeze_sha256
         and admission["offline_mock_regression_admitted"] is True
         and admission["installed_release_mutation_admitted"] is False
         and admission["cloud_execution_admitted"] is False
         and admission["private_science_admitted"] is False
         and admission["provider_or_sdk_execution_admitted"] is False
         and admission["external_wall_s"] == 10, "ROOT_ADMISSION")
    runtime_path = Path(admission["runtime_binding"]["path"])
    runtime_raw = read_regular(runtime_path)
    need(len(runtime_raw) == admission["runtime_binding"]["bytes"]
         and sha(runtime_raw) == admission["runtime_binding"]["sha256"], "RUNTIME_DOCUMENT")
    runtime = json.loads(runtime_raw)
    runtime_before = verify_runtime(runtime)
    output = root / "actual_once"
    output.mkdir(mode=0o700)
    counters = {"cases_started": 0, "cases_completed": 0, "adapter_upload_attempts": 0,
                "adapter_upload_calls_checked": 0, "mock_put_returns": 0,
                "private_observations_retained": 0, "records_completed": 0}
    write_new(output / "INTENT.json", {
        "schema": SCHEMA, "source_freeze_sha256": args.source_freeze_sha256,
        "root_admission_sha256": sha(admission_raw),
        "runtime_binding_sha256": sha(runtime_raw), "case_count": CASE_COUNT,
        "single_process": True, "real_network_calls": 0, "science_calls": 0,
        "limits": {"work_success_wall_s": 8, "direct_exit_wall_s": 9,
                   "required_external_wall_s": 10, "cpu_soft_hard_s": [5, 6],
                   "address_space_bytes": 256 << 20, "cpu_affinity_count": 1,
                   "output_tree_bytes": MAX_OUTPUT, "output_files": MAX_FILES},
    })
    fd = os.open(output / "CASE_RECORDS.jsonl",
                 os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    def emit(record):
        need(time.monotonic() - _STARTED < 8.0, "WORK_DEADLINE")
        need(counters["records_completed"] < MAX_RECORDS, "RECORD_COUNT_CAP")
        body = canonical(record) + b"\n"
        need(len(body) <= 16384, "RECORD_BYTES_CAP")
        view = memoryview(body)
        while view:
            count = os.write(fd, view)
            need(count > 0, "RECORD_SHORT_WRITE")
            view = view[count:]
        os.fsync(fd)
        counters["records_completed"] += 1
    sys.addaudithook(no_network_or_children)
    try:
        spec = importlib.util.spec_from_file_location(
            "frozen_readback_fixture", root / "tests/finite_regression.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.run_fixed_suite(root, output, emit, counters)
        after = verify_freeze(root, freeze)
        need(before == after and runtime_before == verify_runtime(runtime),
             "SOURCE_RUNTIME_AFTER_UNCHANGED")
        need(counters["records_completed"] == 32, "FROZEN_32_RECORDS")
        inventory(output)
        result = {
            "schema": SCHEMA, "status": "COMPLETED_OFFLINE_MOCK_REGRESSION",
            "source_freeze_sha256": args.source_freeze_sha256,
            "counts": counters, "source_runtime_before_after_equal": True,
            "real_network_calls": 0, "real_sdk_imports": 0, "cloud_tasks": 0,
            "private_science_input_bytes": 0, "science_calls": 0,
            "installed_release_writes": 0, "sql_writes": 0,
            "original_job_state_changed": False,
            "claim_scope": "fixed synthetic component cases only; not cloud recovery or end-to-end qualification",
        }
        write_new(output / "RESULT.json", result)
        directory_sync(output)
        wall = time.monotonic() - _STARTED
        usage = resource.getrusage(resource.RUSAGE_SELF)
        cpu = usage.ru_utime + usage.ru_stime
        need(wall < 8.0 and cpu < 5.0, "SUCCESS_RESOURCE_BOUND")
        write_new(output / "TERMINAL.json", {
            "schema": SCHEMA, "local_status": "completed",
            "cpu_since_process_start_s": cpu,
            "wall_since_first_module_monotonic_prefix_s": wall,
            "origins_differ_not_additive": True,
            "external_exit_still_required": True,
            "external_observation": None,
        })
        directory_sync(output)
        final = inventory(output)
        need(time.monotonic() - _STARTED < 8.0, "FINAL_SUCCESS_DEADLINE")
        print(json.dumps({"status": "COMPLETED_OFFLINE_MOCK_REGRESSION",
                          "counts": counters, "output_inventory": final}), flush=True)
        return 0
    except BaseException as exc:
        try:
            write_new(output / "FAILURE.json", {
                "schema": SCHEMA, "status": "FAILED_OFFLINE_MOCK_REGRESSION",
                "error_type": type(exc).__name__,
                "counts_completed_lower_bounds": counters,
                "raw_actual_once_prefix_must_be_collected": True,
                "no_retry": True,
            })
            directory_sync(output)
        except BaseException:
            pass
        return 1
    finally:
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
