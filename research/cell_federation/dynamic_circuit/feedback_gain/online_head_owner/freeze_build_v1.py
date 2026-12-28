"""Source-only preparation and frozen exact command for the new binary leaf."""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

API_COMMIT = "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
PREFIX = "research/cell_federation/dynamic_circuit/feedback_gain/online_head_owner/"
HELPER = "research/cell_federation/persistent_memory/head_comparison/execution_support_v1.py"
HELPER_SHA = "ac2b299de802267b02acdeeba4992e8cc764946d9694ec8879b15955956c3512"
FILES = ("rust_builder/prepare_leaf_v1.py", "rust_builder/compile_leaf_v1.py",
         "run_build_v1.py", "freeze_build_v1.py", "COMPILE_PROTOCOL_V1.md",
         "COMPILE_PROTOCOL_V2.md", "COMPILE_NATURAL_WAIT_AMENDMENT_V1.md",
         "COMPILE_CARGO_PATH_AMENDMENT_V1.md",
         "natural_compile_execution_v1.py", "host_natural_guard_v1.py")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(work, *args):
    command = subprocess.run(["/usr/bin/git", *args], cwd=work, capture_output=True)
    require(command.returncode == 0, "git_read:"+command.stderr.decode(errors="replace")[:4096])
    return command.stdout


def main():
    require(sys.flags.optimize == 0, "nonoptimized_source_preparation")
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--workspace-template", type=Path, required=True)
    parser.add_argument("--lock-template", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--run-output", type=Path, required=True)
    args = parser.parse_args()
    require(all(path.is_absolute() for path in (args.work, args.out, args.run_output,
            args.workspace_template, args.lock_template)) and not args.out.exists()
            and not args.run_output.exists(), "new_absolute_freeze_outputs")
    require(git(args.work, "rev-parse", "HEAD").decode().strip() == args.source_commit,
            "exact_build_source_head")
    require(not git(args.work, "status", "--porcelain").strip(), "clean_build_source_tree")
    sources = []
    for relative in FILES:
        path = args.work/(PREFIX+relative)
        raw = path.read_bytes()
        require(raw == git(args.work, "show", args.source_commit+":"+PREFIX+relative),
                "exact_committed_runner:"+relative)
        if path.suffix == ".py":
            ast.parse(raw, filename=str(path))
        sources.append(dict(path=str(path), bytes=len(raw), sha256=sha(raw),
            git_path=PREFIX+relative, commit=args.source_commit))
    helper_raw = git(args.work, "show", API_COMMIT+":"+HELPER)
    require(sha(helper_raw) == HELPER_SHA, "original_owned_helper")
    args.out.mkdir()
    helper_path = args.out/"PREPARATION_EXECUTION_HELPER.py"
    with helper_path.open("xb") as handle:
        handle.write(helper_raw)
        handle.flush()
        os.fsync(handle.fileno())
    spec = importlib.util.spec_from_file_location("editable_prepare_execution", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    tool_record_path = Path("/Users/qianqi/hepta-f83-continuation-20261227/integration-compile-evidence-v1/TOOLCHAIN.json")
    tool_record_raw = tool_record_path.read_bytes()
    require(sha(tool_record_raw) == "5dcb8685f422a07056b7e528d42d0c39e66676cc730dd9a7770cd07e7bf48c8f",
            "prior_actual_toolchain_original")
    helper.write_bytes_new(args.out/"PRIOR_ACTUAL_TOOLCHAIN.json", tool_record_raw)
    helper.write_json_new(args.out/"RUNNER_SOURCES.json", sources)
    previous = Path("/Users/qianqi/hepta-f83-continuation-20261227/hcsn-runs/editable-native-compile-run-v2")
    prior_rows = []
    for relative in ("FINISH.json", "compiled/BUILD.json", "wrapper/command.start.json",
                     "wrapper/command.finish.json", "wrapper/stdout.log", "wrapper/stderr.log",
                     "compiled/cargo/command.start.json", "compiled/cargo/command.finish.json",
                     "compiled/cargo/stdout.log", "compiled/cargo/stderr.log",
                     "ACTUAL_HOST_RUNNER.py", "ACTUAL_HOST_REQUEST.json", "ACTUAL_HOST_CHILD.json",
                     "ACTUAL_HOST_TIMEOUT_READBACK.json"):
        original = previous/relative
        row = helper.file_record(original)
        destination = args.out/"previous_failure"/relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        helper.write_bytes_new(destination, helper.checked_file(original, row))
        prior_rows.append(row)
    require(json.loads((previous/"FINISH.json").read_bytes())["status"] == "failed",
            "original_first_attempt_remains_failed")
    helper.write_json_new(args.out/"PREVIOUS_FAILURE_BINDING.json", dict(
        original_job="1a2be8a9227-49c7-cfab", original_status="failed", files=prior_rows,
        original_source_archive=helper.file_record(Path(
            "/Users/qianqi/hepta-f83-continuation-20261227/hcsn-runs/editable-native-compile-plan-v2/SOURCES.zip")),
        source_models_or_tests_replayed=0))
    prepared = args.out/"prepared"
    argv = ["/opt/homebrew/bin/python3", "-B",
        str(args.work/(PREFIX+"rust_builder/prepare_leaf_v1.py")), str(args.work),
        str(args.workspace_template), str(args.lock_template), str(prepared)]
    preparation = helper.run_owned(argv, args.work,
        {"PYTHONOPTIMIZE":"0", "PYTHONDONTWRITEBYTECODE":"1"},
        args.out/"preparation", 120)
    require(preparation["terminal_confirmed"] and preparation["terminal_receipt_saved"]
            and preparation["exit_code"] == 0 and not preparation["infrastructure_errors"]
            and not preparation["timed_out"], "source_preparation_failed_originals_retained")
    manifest_path = prepared/"SOURCES.json"
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw)
    bound = [dict(path=row["path"], bytes=row["bytes"], sha256=row["sha256"]) for row in sources]
    for path in (manifest_path, prepared/"natural_compile_execution_v1.py"):
        bound.append(helper.file_record(path))
    compile_script = str(args.work/(PREFIX+"rust_builder/compile_leaf_v1.py"))
    invocation = ["/opt/homebrew/bin/python3", "-B", compile_script,
        "--prepared", str(prepared), "--sources-sha256", sha(manifest_raw),
        "--out", str(args.run_output/"compiled")]
    plan = dict(schema="hepta.editable-feedback.compile-plan.v1",
        prepared=str(prepared), output=str(args.run_output), one_compile_only=True,
        api_commit=API_COMMIT, wrapper_commit=manifest["wrapper_commit"],
        compile_script=compile_script, sources_sha256=sha(manifest_raw),
        outer_script=str(args.work/(PREFIX+"run_build_v1.py")),
        host_guard=str(args.work/(PREFIX+"host_natural_guard_v1.py")),
        argv=invocation, cwd=str(prepared/"leaf"/"codex-rs"),
        environment={"PYTHONOPTIMIZE":"0", "PYTHONDONTWRITEBYTECODE":"1"},
        bound_files=bound, model_calls=0, tests_executed=0, binary_invocations=0)
    helper.write_json_new(args.out/"COMPILE_PLAN.json", plan)
    plan_raw = (args.out/"COMPILE_PLAN.json").read_bytes()
    command = " ".join(["exec", "/opt/homebrew/bin/python3", "-B",
        str(args.work/(PREFIX+"run_build_v1.py")), "--plan",
        str(args.out/"COMPILE_PLAN.json"), "--plan-sha256", sha(plan_raw)])
    require(all(" " not in str(path) for path in (args.work, args.out, args.run_output)),
            "shell_paths_have_no_spaces")
    start = dict(host="mac", cwd=str(args.work), command=command,
        env={"PYTHONOPTIMIZE":"0", "PYTHONDONTWRITEBYTECODE":"1"},
        idempotency_key="f83-editable-feedback-native-compile-v3")
    helper.write_json_new(args.out/"START_COMMAND.json", start)
    for row in sources:
        source_path = Path(row["path"])
        raw = source_path.read_bytes()
        require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                "runner_changed_during_prepare")
        destination = args.out/"runner_sources"/Path(row["git_path"]).relative_to(PREFIX)
        destination.parent.mkdir(parents=True, exist_ok=True)
        helper.write_bytes_new(destination, raw)
    helper.write_json_new(args.out/"PREPARATION_RECEIPT.json", dict(
        schema="hepta.editable-feedback.compile-preparation.v1",
        source_commit=args.source_commit, api_commit=API_COMMIT,
        wrapper_commit=manifest["wrapper_commit"], preparation=preparation,
        manifest=helper.file_record(manifest_path),
        complete_original_crate_files=len(manifest["complete_original_crates"]),
        compiled_inputs=len(manifest["compiled_inputs"]),
        source_files_unchanged=True, syntax_parse_only=True,
        compile_requests=0, tests_executed=0, model_calls=0, binary_invocations=0))
    payload = []
    for path in sorted(args.out.rglob("*")):
        if path.is_dir():
            continue
        require(path.is_file() and not path.is_symlink(), "regular_archive_payload")
        row = helper.file_record(path)
        row["archive_path"] = path.relative_to(args.out).as_posix()
        payload.append(row)
    helper.write_json_new(args.out/"ARCHIVE_MANIFEST.json", dict(
        schema="hepta.editable-feedback.compile-source-archive.v1", members=payload))
    archive_path = args.out/"SOURCES.zip"
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=9) as archive:
        for row in payload:
            raw = helper.checked_file(row["path"], row)
            archive.writestr(row["archive_path"], raw)
        archive.writestr("ARCHIVE_MANIFEST.json", (args.out/"ARCHIVE_MANIFEST.json").read_bytes())
    with zipfile.ZipFile(archive_path) as archive:
        require(archive.testzip() is None and len(archive.infolist()) == len(payload)+1,
                "source_archive_complete")
        for row in payload:
            raw = archive.read(row["archive_path"])
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                    "source_archive_payload_mismatch")
    index = dict(schema="hepta.editable-feedback.compile-freeze.v1",
        source_commit=args.source_commit, api_commit=API_COMMIT,
        wrapper_commit=manifest["wrapper_commit"], source_files=sources,
        source_manifest=helper.file_record(manifest_path), source_archive=helper.file_record(archive_path),
        archive_manifest=helper.file_record(args.out/"ARCHIVE_MANIFEST.json"),
        archive_members=len(payload)+1, archive_payloads=len(payload),
        compile_plan=helper.file_record(args.out/"COMPILE_PLAN.json"),
        start_command=helper.file_record(args.out/"START_COMMAND.json"),
        preparation=helper.file_record(args.out/"PREPARATION_RECEIPT.json"),
        compile_requests=0, tests_executed=0, model_calls=0, binary_invocations=0)
    helper.write_json_new(args.out/"INDEX.json", index)
    print(json.dumps(dict(index=helper.file_record(args.out/"INDEX.json"),
        source_manifest_sha256=sha(manifest_raw), archive=index["source_archive"],
        compile_requests=0, tests_executed=0, model_calls=0), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
