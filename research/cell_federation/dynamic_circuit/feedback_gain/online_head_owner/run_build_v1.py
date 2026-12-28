"""Observe one whole compile-wrapper process, including its persistence."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

HELPER_SHA = "e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75"
MAX_CONTROL = 1048576


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def raw_file(path, maximum=MAX_CONTROL):
    require(path.is_file() and not path.is_symlink(), "regular_bound_file:"+str(path))
    before = path.stat()
    require(before.st_size <= maximum, "bounded_file:"+str(path))
    with path.open("rb") as handle:
        raw = handle.read(maximum+1)
    after = path.stat()
    fields = lambda value:(value.st_dev, value.st_ino, value.st_size,
        value.st_mtime_ns, value.st_ctime_ns)
    require(len(raw) <= maximum and len(raw) == after.st_size
        and fields(before) == fields(after), "stable_bound_file:"+str(path))
    return raw


def record(path):
    raw = raw_file(path)
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    require(sys.flags.optimize == 0, "nonoptimized_python_required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    require(args.plan.is_absolute(), "absolute_compile_plan")
    plan_raw = raw_file(args.plan)
    require(hashlib.sha256(plan_raw).hexdigest() == args.plan_sha256, "frozen_compile_plan")
    plan = json.loads(plan_raw)
    require(plan["schema"] == "hepta.editable-feedback.compile-plan.v1"
            and plan["one_compile_only"] is True and plan["model_calls"] == 0,
            "compile_only_scope")
    prepared, output = Path(plan["prepared"]), Path(plan["output"])
    require(prepared.is_absolute() and output.is_absolute() and not output.exists(),
            "new_absolute_compile_directory")
    require(plan["argv"] == ["/opt/homebrew/bin/python3", "-B",
        plan["compile_script"], "--prepared", str(prepared),
        "--sources-sha256", plan["sources_sha256"], "--out", str(output/"compiled")]
        and plan["cwd"] == str(prepared/"leaf"/"codex-rs"),
        "exact_compile_wrapper_invocation")
    bound = plan["bound_files"]
    before = [record(Path(row["path"])) for row in bound]
    require(before == bound, "complete_frozen_build_runner_inputs")
    helper_path = prepared/"natural_compile_execution_v1.py"
    require(record(helper_path)["sha256"] == HELPER_SHA, "frozen_owned_helper")
    spec = importlib.util.spec_from_file_location("editable_compile_execution", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    output.mkdir()
    helper.write_json_new(output/"SOURCE_BEFORE.json", before)
    guard_spec = importlib.util.spec_from_file_location(
        "editable_actual_host_guard", Path(plan["host_guard"]))
    guard = importlib.util.module_from_spec(guard_spec)
    guard_spec.loader.exec_module(guard)
    expected_command = ("exec /opt/homebrew/bin/python3 -B "+plan["outer_script"]
        +" --plan "+str(args.plan)+" --plan-sha256 "+args.plan_sha256)
    actual_host = guard.verify(output, expected_command, plan["environment"], helper)
    command = helper.run_owned(plan["argv"], plan["cwd"], plan["environment"],
                               output/"wrapper", 660)
    after, after_errors = [], []
    for row in bound:
        try:
            after.append(record(Path(row["path"])))
        except BaseException as exc:
            after_errors.append(dict(path=row["path"], type=type(exc).__name__, message=str(exc)))
    helper.write_json_new(output/"SOURCE_AFTER.json", dict(records=after, errors=after_errors))
    build, build_error = None, None
    try:
        build_raw = raw_file(output/"compiled"/"BUILD.json")
        build = json.loads(build_raw)
        require(build["schema"] == "hepta.editable-feedback.rust-build.v1"
                and build["status"] == "passed" and build["source_and_locks_unchanged"]
                and build["binary_invocations"] == 0 and build["tests_executed"] == 0,
                "whole_wrapper_build_result")
    except BaseException as exc:
        build_error = dict(type=type(exc).__name__, message=str(exc))
    passed = (command["terminal_confirmed"] and command["terminal_receipt_saved"]
        and command["exit_code"] == 0 and not command["infrastructure_errors"]
        and not command["timed_out"] and before == after and not after_errors
        and build_error is None)
    result = dict(schema="hepta.editable-feedback.compile-outer.v1",
        status="passed" if passed else "failed",
        plan_path=str(args.plan), plan_sha256=args.plan_sha256, actual_host=actual_host,
        source_before=before, source_after=after, source_after_errors=after_errors,
        source_unchanged=before == after and not after_errors,
        owned_wrapper_command=command, build_error=build_error,
        build_receipt=record(output/"compiled"/"BUILD.json") if build is not None else None,
        outer_work_before_terminal_publication_wall_ns=time.monotonic_ns()-start,
        outer_process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
        timing_scope="owned wrapper includes setup, Cargo, collection, BUILD and BUILD_PIN persistence; outer terminal publication excluded",
        tests_executed=0, model_calls=0, binary_invocations=0)
    helper.write_json_new(output/"FINISH.json", result)
    print(json.dumps(dict(status=result["status"], receipt=record(output/"FINISH.json"),
                         tests_executed=0, model_calls=0, binary_invocations=0), sort_keys=True),
          flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
