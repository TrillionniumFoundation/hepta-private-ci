"""Observe one complete compiler wrapper; no native model invocation or retry."""
import argparse
import hashlib
import importlib.util
import json
import shlex
from pathlib import Path
import sys
import time
import traceback

HELPER_SHA = "e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75"
HOST_GUARD_SHA = "d1832a3c09fe086c8970b0381480b0f452f74ae11d61b6d627e46e51ca19ee9f"
API_COMMIT = "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
WRAPPER_COMMIT = "aa0dbca8513af19d8ca76034e81e71a8abe8548c"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, limit=1048576):
    require(path.is_absolute() and path.is_file() and not path.is_symlink(), "ordinary_absolute_file")
    before = path.stat()
    require(before.st_size <= limit, "read_budget")
    raw = path.read_bytes()
    after = path.stat()
    stamp = lambda row:(row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    require(stamp(before) == stamp(after) and len(raw) == before.st_size, "read_changed")
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bound_files(rows):
    result = []
    for row in rows:
        raw = read(Path(row["path"]), 134217728)
        require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                "frozen_input_changed:"+row["path"])
        result.append(dict(path=row["path"], bytes=len(raw), sha256=sha(raw)))
    return result


def main():
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    require(sys.flags.optimize == 0, "nonoptimized_python_required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    raw = read(args.plan)
    require(sha(raw) == args.plan_sha256, "exact_compile_plan")
    plan = json.loads(raw)
    require(plan["schema"] == "hepta.memory-ridge.producer.compile-plan.v1"
            and plan["api_commit"] == API_COMMIT and plan["wrapper_commit"] == WRAPPER_COMMIT
            and plan["tests_executed"] == plan["model_calls"] == plan["binary_invocations"] == 0
            and plan["one_compile_only"] is True, "compile_only_plan")
    prepared, out = Path(plan["prepared"]), Path(plan["output"])
    require(prepared.is_absolute() and out.is_absolute() and not out.exists(), "new_build_root")
    require(plan["argv"] == ["/opt/homebrew/bin/python3", "-B", plan["compile_script"],
        "--prepared", str(prepared), "--sources-sha256", plan["sources_sha256"],
        "--out", str(out/"compiled")], "exact_inner_compiler_argv")
    require(plan["cwd"] == str(prepared/"leaf/codex-rs")
            and plan["environment"] == dict(PYTHONOPTIMIZE="0", PYTHONDONTWRITEBYTECODE="1"),
            "exact_build_context")
    helper_path = prepared/"natural_compile_execution_v1.py"
    helper_raw = read(helper_path)
    require(sha(helper_raw) == HELPER_SHA, "original_natural_execution_helper")
    spec = importlib.util.spec_from_file_location("ridge_compile_owned_observer", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    out.mkdir()
    before = after = command = build = binary = None
    error = after_error = host_guard = None
    command_requested = False
    try:
        before = bound_files(plan["bound_files"])
        helper.write_json_new(out/"INPUTS_BEFORE.json", before)
        require(plan["outer_script"] == str(Path(__file__).absolute()),
                "exact_outer_entry")
        guard_path = Path(plan["host_guard"])
        require(sha(read(guard_path)) == HOST_GUARD_SHA, "reviewed_host_natural_guard")
        guard_spec = importlib.util.spec_from_file_location("ridge_actual_host_guard", guard_path)
        guard_module = importlib.util.module_from_spec(guard_spec)
        guard_spec.loader.exec_module(guard_module)
        host_command = "exec "+shlex.join(["/opt/homebrew/bin/python3", "-B",
            plan["outer_script"], "--plan", str(args.plan), "--plan-sha256", args.plan_sha256])
        host_guard = guard_module.verify(out, host_command, plan["environment"], helper)
        require(host_guard["actual_timeout_seconds"] is None
                and host_guard["selected_worker_deadline"] is None, "actual_host_without_deadline")
        helper.write_json_new(out/"START.json", dict(plan_path=str(args.plan),
            plan_sha256=sha(raw), plan=plan, python_optimize=sys.flags.optimize,
            started_monotonic_ns=began, tests=0, model_calls=0))
        command_requested = True
        command = helper.run_owned(plan["argv"], Path(plan["cwd"]), plan["environment"],
                                   out/"wrapper", 1800)
        require(command["terminal_confirmed"] and command["terminal_receipt_saved"]
                and command["exit_code"] == 0 and not command["timed_out"]
                and not command["infrastructure_errors"], "actual_compiler_wrapper_failed")
        build_raw = read(out/"compiled/BUILD.json")
        build = json.loads(build_raw)
        require(build["schema"] == "hepta.memory-ridge.producer.rust-build.v1"
                and build["status"] == "passed" and build["error"] is None
                and build["source_after_error"] is None and build["tool_after_error"] is None
                and build["source_and_locks_unchanged"] is True
                and build["tool_bytes_unchanged"] is True
                and build["source_manifest_sha256"] == plan["sources_sha256"]
                and build["wrapper_commit"] == WRAPPER_COMMIT
                and build["api_commit"] == API_COMMIT, "actual_final_build_receipt")
        pin = json.loads(read(out/"compiled/BUILD_PIN.json"))
        binary = build["binary"]
        binary_raw = read(Path(binary["path"]), 16777216)
        require(pin == dict(receipt_sha256=sha(build_raw),
            source_manifest_sha256=plan["sources_sha256"], binary_sha256=sha(binary_raw),
            binary_bytes=len(binary_raw), wrapper_commit=WRAPPER_COMMIT)
            and binary["sha256"] == pin["binary_sha256"]
            and binary["bytes"] == pin["binary_bytes"], "actual_binary_and_final_pin")
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc),
                     traceback="".join(traceback.format_exception(exc)))
        try:
            print(json.dumps(dict(original_build_wrapper_error=error)), file=sys.stderr, flush=True)
        except BaseException:
            pass
    finally:
        try:
            after = bound_files(plan["bound_files"])
            helper.write_json_new(out/"INPUTS_AFTER.json", after)
        except BaseException as exc:
            after_error = dict(type=type(exc).__name__, message=str(exc),
                              traceback="".join(traceback.format_exception(exc)))
    passed = (error is None and after_error is None and before is not None
              and before == after and binary is not None)
    finish = dict(schema="hepta.memory-ridge.producer.compile-finish.v1",
        status="passed" if passed else "failed", plan_sha256=sha(raw), command=command,
        wrapper_command_requested=command_requested, error=error, after_error=after_error,
        actual_host_guard=host_guard,
        inputs_unchanged=before is not None and before == after, binary=binary,
        build_receipt_path=str(out/"compiled/BUILD.json"),
        setup_through_finish_assembly_wall_ns=time.monotonic_ns()-began,
        outer_process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
        outer_driver_cost_is_partial=True,
        timing_scope="owned compiler-wrapper cost includes its setup, checks, Cargo wait, receipt persistence and return; outer driver samples exclude this FINISH publication",
        tests_executed=0, model_calls=0, binary_invocations=0, automatic_retry=False)
    try:
        helper.write_json_new(out/"FINISH.json", finish)
    except BaseException as exc:
        print(json.dumps(dict(finish_retention_failed=dict(type=type(exc).__name__,
            message=str(exc)), original_error=error)), file=sys.stderr, flush=True)
        raise
    print(json.dumps(dict(status=finish["status"], binary=binary,
        finish_path=str(out/"FINISH.json"), build_model_invocations=0)), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
