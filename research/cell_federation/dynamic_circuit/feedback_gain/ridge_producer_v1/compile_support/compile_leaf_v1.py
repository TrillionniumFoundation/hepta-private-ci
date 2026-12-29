"""One exact offline binary compilation; never invoke the resulting binary."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import tomllib
import traceback

API_COMMIT = "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
WRAPPER_COMMIT = "aa0dbca8513af19d8ca76034e81e71a8abe8548c"
HELPER_SHA = "e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75"
HELPER_COMMIT = "36c67d771996091d5a9f3251a7ed8774c0dc7408"
CARGO = "/opt/homebrew/opt/rustup/bin/cargo"
RUSTC = "/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin/rustc"
TOOL_PINS = (
    (CARGO, "/opt/homebrew/Cellar/rustup/1.28.2/bin/rustup-init", 11188704,
     "a825b51cc6dbe52a1d1feed44491a04ac122a002fd833a1bf70f7dbd1dfe4b72"),
    ("/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin/cargo",
     "/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin/cargo", 31817288,
     "fec239e6b74df873f54ef52912bfcfcc8d8414bc14a7ae1e0be80460bae72841"),
    (RUSTC, RUSTC, 412504, "c5922366bfe3d6d028a65d626f4e629b3adad066995cf0b60c8a4b617bba5ffe"),
)
BINARY_NAME = "hepta-memory-ridge-producer"
MAX_CONTROL, MAX_BINARY = 1048576, 16777216


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path, maximum):
    require(path.is_file() and not path.is_symlink(), "ordinary_file:"+str(path))
    before = path.stat()
    require(0 <= before.st_size <= maximum, "bounded_file:"+str(path))
    with path.open("rb") as handle:
        raw = handle.read(maximum+1)
    after = path.stat()
    fields = lambda value:(value.st_dev, value.st_ino, value.st_size,
                           value.st_mtime_ns, value.st_ctime_ns)
    require(len(raw) <= maximum and len(raw) == after.st_size
            and fields(before) == fields(after), "stable_file:"+str(path))
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def tool_snapshot():
    result = []
    for configured, resolved, size, expected in TOOL_PINS:
        require(os.path.realpath(configured) == resolved, "actual_compiler_tool_resolution")
        raw = read(Path(resolved), 67108864)
        require(len(raw) == size and sha(raw) == expected, "actual_compiler_tool_bytes")
        result.append(dict(configured_path=configured, resolved_path=resolved,
                           bytes=len(raw), sha256=sha(raw)))
    return result


def load_helper(prepared):
    path = prepared/"natural_compile_execution_v1.py"
    raw = read(path, MAX_CONTROL)
    require(sha(raw) == HELPER_SHA, "exact_owned_execution_helper")
    spec = importlib.util.spec_from_file_location("ridge_frozen_execution_helper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot(manifest, prepared):
    leaf = Path(manifest["leaf"])
    require(leaf == prepared/"leaf" and leaf.is_absolute(), "prepared_leaf_identity")
    result, failures = [], []
    for row in manifest["compiled_inputs"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts,
                "compiled_relative_path")
        try:
            raw = read(leaf/relative, 134217728)
            actual = dict(path=str(leaf/relative), bytes=len(raw), sha256=sha(raw))
            result.append(actual)
            if actual["bytes"] != row["bytes"] or actual["sha256"] != row["sha256"]:
                failures.append("compiled_source_changed:"+str(relative))
        except BaseException as exc:
            result.append(dict(path=str(leaf/relative), error=type(exc).__name__, message=str(exc)))
            failures.append("compiled_source_unreadable:"+str(relative))
    helper = manifest["execution_helper"]
    require(helper["path"] == str(prepared/"natural_compile_execution_v1.py")
            and helper["commit"] == HELPER_COMMIT and helper["sha256"] == HELPER_SHA,
            "execution_helper_manifest")
    try:
        raw = read(Path(helper["path"]), MAX_CONTROL)
        result.append(dict(path=helper["path"], bytes=len(raw), sha256=sha(raw)))
        if len(raw) != helper["bytes"] or sha(raw) != helper["sha256"]:
            failures.append("execution_helper_changed")
    except BaseException as exc:
        result.append(dict(path=helper["path"], error=type(exc).__name__, message=str(exc)))
        failures.append("execution_helper_unreadable")
    return result, failures


def main():
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    require(sys.flags.optimize == 0, "nonoptimized_python_required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared", required=True, type=Path)
    parser.add_argument("--sources-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    require(args.prepared.is_absolute() and args.out.is_absolute()
            and not args.out.exists(), "new_absolute_compile_output")
    source_path = args.prepared/"SOURCES.json"
    raw = read(source_path, MAX_CONTROL)
    require(sha(raw) == args.sources_sha256, "exact_source_manifest")
    manifest = json.loads(raw)
    require(manifest["schema"] == "hepta.memory-ridge.producer.rust-leaf.v1"
            and manifest["api_commit"] == API_COMMIT
            and manifest["wrapper_commit"] == WRAPPER_COMMIT,
            "frozen_compile_source_commits")
    helper = load_helper(args.prepared)
    args.out.mkdir()
    before, after, command, binary, error = None, None, None, None, None
    cargo_requested = False
    after_error = tool_after_error = None
    tools_before = tools_after = None
    try:
        before, before_failures = snapshot(manifest, args.prepared)
        helper.write_json_new(args.out/"SOURCE_BEFORE.json", dict(records=before, failures=before_failures))
        require(not before_failures, "frozen_source_before_not_valid")
        tools_before = tool_snapshot()
        helper.write_json_new(args.out/"TOOLS_BEFORE.json", tools_before)
        leaf = Path(manifest["leaf"])/"codex-rs"
        toolchain = tomllib.loads(read(leaf/"rust-toolchain.toml", MAX_CONTROL).decode())
        require(toolchain["toolchain"]["channel"] == "1.96.0", "actual_pinned_toolchain")
        argv = [CARGO, "build", "--offline", "--locked", "--release",
                "-p", "codex-hepta-neuron", "--bin", BINARY_NAME]
        environment = dict(PATH="/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/usr/bin:/bin",
            PYTHONOPTIMIZE="0", PYTHONDONTWRITEBYTECODE="1",
            CARGO_TARGET_DIR=str(args.out/"target"), CARGO_NET_OFFLINE="true",
            CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="2", RUSTFLAGS="",
            CARGO_ENCODED_RUSTFLAGS="", RUSTC_WRAPPER="", RUSTC_WORKSPACE_WRAPPER="",
            RUSTUP_TOOLCHAIN=toolchain["toolchain"]["channel"],
            RUSTUP_HOME="/Users/qianqi/.rustup", RUSTC=RUSTC)
        cargo_requested = True
        command = helper.run_owned(argv, leaf, environment, args.out/"cargo", 600)
        require(command["terminal_confirmed"] and command["terminal_receipt_saved"]
                and command["exit_code"] == 0 and not command["timed_out"]
                and not command["infrastructure_errors"], "actual_cargo_compile_not_successful")
        binary_path = args.out/"target"/"release"/BINARY_NAME
        binary_raw = read(binary_path, MAX_BINARY)
        require(os.access(binary_path, os.X_OK) and binary_raw, "actual_compiled_executable")
        binary = dict(path=str(binary_path), bytes=len(binary_raw), sha256=sha(binary_raw))
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc),
                     traceback="".join(traceback.format_exception(exc)))
    finally:
        try:
            after, after_failures = snapshot(manifest, args.prepared)
            helper.write_json_new(args.out/"SOURCE_AFTER.json", dict(records=after, failures=after_failures))
            require(not after_failures, "frozen_source_after_not_valid")
        except BaseException as exc:
            after_error = dict(type=type(exc).__name__, message=str(exc),
                              traceback="".join(traceback.format_exception(exc)))
        try:
            tools_after = tool_snapshot()
            helper.write_json_new(args.out/"TOOLS_AFTER.json", tools_after)
        except BaseException as exc:
            tool_after_error = dict(type=type(exc).__name__, message=str(exc),
                                    traceback="".join(traceback.format_exception(exc)))
    unchanged = before is not None and after is not None and before == after and after_error is None
    receipt = dict(schema="hepta.memory-ridge.producer.rust-build.v1",
        api_commit=API_COMMIT, wrapper_commit=WRAPPER_COMMIT,
        source_manifest_path=str(source_path), source_manifest_sha256=sha(raw),
        build=command, binary=binary, source_before=before, source_after=after,
        source_and_locks_unchanged=unchanged, error=error, source_after_error=after_error,
        tool_before=tools_before, tool_after=tools_after, tool_after_error=tool_after_error,
        tool_bytes_unchanged=tools_before is not None and tools_before == tools_after,
        status="passed" if error is None and unchanged and binary is not None
            and tools_before is not None and tools_before == tools_after and tool_after_error is None else "failed",
        cargo_command_requests=int(cargo_requested),
        wrapper_work_through_receipt_preparation_wall_ns=time.monotonic_ns()-started,
        wrapper_process_cpu_ns_excluding_children=time.process_time_ns()-cpu,
        timing_scope="partial wrapper work; outer owned process includes receipt publication and return",
        tests_executed=0, model_calls=0, binary_invocations=0)
    helper.write_json_new(args.out/"BUILD.json", receipt)
    receipt_raw = read(args.out/"BUILD.json", MAX_CONTROL)
    if receipt["status"] == "passed":
        pin = dict(receipt_sha256=sha(receipt_raw), source_manifest_sha256=sha(raw),
            binary_sha256=binary["sha256"], binary_bytes=binary["bytes"],
            wrapper_commit=WRAPPER_COMMIT)
        helper.write_json_new(args.out/"BUILD_PIN.json", pin)
    print(json.dumps(dict(status=receipt["status"],
        build_receipt_path=str(args.out/"BUILD.json"), build_receipt_sha256=sha(receipt_raw),
        binary=binary, tests_executed=0, model_calls=0, binary_invocations=0), sort_keys=True),
        flush=True)
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
