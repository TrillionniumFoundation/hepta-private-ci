"""One explicit bounded execution; every partial child artifact is retained."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time

from frozen_contract_v1 import (
    HERE, OUTPUT, EXPERIMENT_ID, CPU_SECONDS, WALL_SECONDS, ADDRESS_SPACE_BYTES,
    OUTPUT_LIMIT, MIN_FREE_DISK, verify_freeze, verify_runtime, output_files,
    output_size, output_manifest, sha,
)


def write_control(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
                      indent=2, allow_nan=False) + "\n").encode()
    if output_size() + len(raw) > OUTPUT_LIMIT:
        raise RuntimeError("total output limit would be exceeded by control record")
    with (OUTPUT / name).open("xb") as file:
        file.write(raw)
    return {"path": name, "bytes": len(raw), "sha256": sha(raw)}


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE_BYTES, ADDRESS_SPACE_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_LIMIT, OUTPUT_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def usage_dict(usage):
    return {
        "user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
        "max_rss_kib_linux": usage.ru_maxrss,
        "minor_faults": usage.ru_minflt, "major_faults": usage.ru_majflt,
        "block_inputs": usage.ru_inblock, "block_outputs": usage.ru_oublock,
        "voluntary_context_switches": usage.ru_nvcsw,
        "involuntary_context_switches": usage.ru_nivcsw,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute-frozen-once", action="store_true", required=True)
    parser.add_argument("--expected-freeze", required=True)
    args = parser.parse_args()
    if len(args.expected_freeze) != 64 or any(c not in "0123456789abcdef" for c in args.expected_freeze):
        raise SystemExit("expected-freeze must be one full lower-case SHA256")
    if OUTPUT.exists():
        raise SystemExit("one-shot execution directory already exists; refusing another run")
    pins = verify_freeze(args.expected_freeze, allow_execution=False)
    runtime = verify_runtime()
    free = shutil.disk_usage(HERE).free
    if free < MIN_FREE_DISK:
        raise SystemExit("insufficient persistent free disk before science")
    OUTPUT.mkdir()
    start_wall = time.monotonic()
    start_cpu = time.process_time()
    before_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    command = [
        sys.executable, "-B", str(HERE / "gain_floor_sse_v1.py"), "--frozen-child",
        "--expected-freeze", args.expected_freeze,
    ]
    start = {
        "experiment_id": EXPERIMENT_ID,
        "expected_freeze_sha256": args.expected_freeze,
        "utc_started": datetime.now(timezone.utc).isoformat(),
        "command": command, "cwd": str(HERE),
        "runtime_before": runtime, "source_files_verified": len(pins),
        "free_disk_bytes_before": free,
        "limits": {
            "child_cpu_seconds": CPU_SECONDS, "child_wall_seconds": WALL_SECONDS,
            "child_address_space_bytes": ADDRESS_SPACE_BYTES,
            "child_single_file_limit_bytes": OUTPUT_LIMIT,
            "directory_total_limit_bytes": OUTPUT_LIMIT,
            "outer_required_timeout_seconds": 265,
        },
        "environment": {
            "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED"),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        "no_automatic_retry": True,
        "scientific_target": "same saved P15 design, original gain floor, distinct SSE-only objective",
    }
    if Path("/proc/meminfo").is_file():
        start["meminfo_before"] = Path("/proc/meminfo").read_text()
    if hasattr(os, "getloadavg"):
        start["loadavg_before"] = list(os.getloadavg())
    write_control("START.json", start)
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONHASHSEED"] = "0"
    timed_out = False
    launch_error = None
    returncode = None
    process = None
    with (OUTPUT / "stdout.log").open("xb") as stdout, (OUTPUT / "stderr.log").open("xb") as stderr:
        try:
            process = subprocess.Popen(
                command, cwd=HERE, env=environment, stdout=stdout, stderr=stderr,
                start_new_session=True, preexec_fn=child_limits,
            )
            try:
                returncode = process.wait(timeout=WALL_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    returncode = process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    returncode = process.wait()
        except BaseException as error:
            launch_error = {"type": type(error).__name__, "message": str(error)}
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                returncode = process.wait()
    after_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    source_check_error = None
    runtime_check_error = None
    try:
        verify_freeze(args.expected_freeze, allow_execution=True)
    except BaseException as error:
        source_check_error = {"type": type(error).__name__, "message": str(error)}
    try:
        verify_runtime()
    except BaseException as error:
        runtime_check_error = {"type": type(error).__name__, "message": str(error)}
    report = None
    report_read_error = None
    if (OUTPUT / "REPORT.json").is_file():
        try:
            report = json.loads((OUTPUT / "REPORT.json").read_text())
        except BaseException as error:
            report_read_error = {"type": type(error).__name__, "message": str(error)}
    controls = ["REPORT.json", "COUNTS.json", "CHECKS.json", "ERRORS.json",
                "INPUTS_BEFORE.json", "INPUTS_AFTER.json", "CORE_OUTPUT_MANIFEST.json"]
    missing_controls = [name for name in controls if not (OUTPUT / name).is_file()]
    used_before_control = output_size()
    complete_process = (
        returncode == 0 and not timed_out and launch_error is None
        and source_check_error is None and runtime_check_error is None
        and not missing_controls and report_read_error is None
        and used_before_control <= OUTPUT_LIMIT
    )
    result = {
        "experiment_id": EXPERIMENT_ID,
        "process_exit_code": returncode,
        "process_completed_with_intact_evidence": complete_process,
        "core_result_status": report.get("status") if report else None,
        "all_16_faces_completed": report.get("status") == "completed" if report else False,
        "timed_out": timed_out, "launch_error": launch_error,
        "source_check_error": source_check_error,
        "runtime_check_error": runtime_check_error,
        "report_read_error": report_read_error,
        "missing_controls": missing_controls,
        "child_usage_before": usage_dict(before_children),
        "child_usage_after": usage_dict(after_children),
        "child_user_seconds": after_children.ru_utime - before_children.ru_utime,
        "child_system_seconds": after_children.ru_stime - before_children.ru_stime,
        "launcher_wall_seconds_before_final_control": time.monotonic() - start_wall,
        "launcher_own_cpu_seconds_before_final_control": time.process_time() - start_cpu,
        "output_bytes_before_final_control": used_before_control,
        "source_freeze_sha256": args.expected_freeze,
        "new_native_calls": 0, "new_target_generation_calls": 0,
        "no_automatic_retry": True,
        "scope": "one new saved-data SSE-only fitting event, not old ridge improvement or independent validation",
    }
    try:
        launch_pin = write_control("LAUNCH_RESULT.json", result)
        final_pin = write_control("FINAL_OUTPUT_MANIFEST.json", {
            "experiment_id": EXPERIMENT_ID, "files": output_manifest(), "self_excluded": True,
            "all_child_streams_closed_before_manifest": True,
        })
    except BaseException as error:
        print(json.dumps({"final_control_write_failed": type(error).__name__,
                          "message": str(error), "result": result}, allow_nan=False), flush=True)
        return 1
    print(json.dumps({
        "result": result, "launch_result_pin": launch_pin, "final_manifest_pin": final_pin,
        "final_regular_output_files": len(output_files()),
        "final_output_bytes": output_size(),
    }, allow_nan=False), flush=True)
    return 0 if complete_process else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
