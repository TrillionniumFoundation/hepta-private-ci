"""Prepare one immutable bridge source package without running any model or control."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import traceback
import zipfile

PREFIX = "research/cell_federation/dynamic_circuit/feedback_gain/ridge_bridge_v1/"
OWNER = "research/cell_federation/dynamic_circuit/feedback_gain/online_head_owner/"
PRODUCER = "research/cell_federation/dynamic_circuit/feedback_gain/ridge_producer_v1/"
OWNER_COMMIT = "97763ef4b42105ed2cf376e09d27ded7cdc14445"
PRODUCER_COMMIT = "aa0dbca8513af19d8ca76034e81e71a8abe8548c"
PROTOCOL_SHA = "85b2c0e1858c0c7341ff709436a7c1cf7acc1f760ce26f6f2acd179c23b41c39"
HELPER_SHA = "e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75"
RISK = (
    ("risk_budget_ledger.py", "de29fcd583cce4622fb073267f74531c766c5ab6d40ee850b950df7dd98de566"),
    ("sequential_utility.py", "9c0999b172030505562fb9d05f81bedd511e35970d2e7f4f6fdd40ce13a9d573"),
)
RISK_RECORD = "research/cell_federation/memory_router_adapter/feedback/OWNER_RISK_INPUT_V1.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(work, *args):
    child = subprocess.run(["/usr/bin/git", *args], cwd=work, capture_output=True)
    require(child.returncode == 0, "git_read:"+child.stderr.decode(errors="replace")[:2048])
    return child.stdout


def freeze(args):
    require(sys.flags.optimize == 0, "nonoptimized_bridge_freeze")
    require(all(value.is_absolute() for value in (args.work, args.owner_build_path,
        args.owner_pin, args.producer_build_path, args.producer_pin, args.risk_source,
        args.out, args.run_output)) and not args.out.exists()
        and not args.run_output.exists(), "new_absolute_bridge_freeze_scope")
    require(git(args.work, "rev-parse", "HEAD").decode().strip() == args.source_commit
        and not git(args.work, "status", "--porcelain").strip(), "clean_exact_bridge_source")
    require(sha((args.work/(OWNER+"natural_compile_execution_v1.py")).read_bytes())
            == HELPER_SHA, "same_numerically_inert_persistence_helper")
    sys.path.insert(0, str(args.work))
    from research.cell_federation.dynamic_circuit.feedback_gain.online_head_owner import (
        natural_compile_execution_v1 as helper)
    from research.cell_federation.dynamic_circuit.feedback_gain.ridge_bridge_v1.closure_v1 import closure
    from research.cell_federation.dynamic_circuit.feedback_gain.ridge_bridge_v1.freeze_builds_v1 import retain_build
    args.out.mkdir(mode=0o700)
    roots = [args.work/(PREFIX+name) for name in ("entry_v1.py", "run_v1.py")]
    found, dynamic, optional = closure(args.work, roots)
    static_count = len(found)
    for name in ("PROTOCOL_V1.json", "PROTOCOL_V2.json", "README.md", "RUNNER_V1.md",
                 "freeze_v1.py", "freeze_builds_v1.py", "closure_v1.py"):
        found[PREFIX+name] = (args.work/(PREFIX+name)).read_bytes()
    producer_paths = git(args.work, "ls-tree", "-r", "--name-only", PRODUCER_COMMIT,
                         "--", PRODUCER).decode().splitlines()
    producer_paths = [name for name in producer_paths if name.endswith((".py", ".rs"))]
    require(len(producer_paths) == 16, "all_sixteen_actual_producer_sources")
    for name in producer_paths:
        raw = (args.work/name).read_bytes()
        require(raw == git(args.work, "show", PRODUCER_COMMIT+":"+name),
                "producer_immutable_runtime_or_wrapper:"+name)
        found[name] = raw
    project, bound, owner_unchanged = [], [], []
    for relative, raw in sorted(found.items()):
        blob = git(args.work, "rev-parse", args.source_commit+":"+relative).decode().strip()
        require(raw == git(args.work, "cat-file", "blob", blob), "current_git_source:"+relative)
        if relative.startswith(OWNER):
            require(raw == git(args.work, "show", OWNER_COMMIT+":"+relative),
                    "existing_owner_source_changed:"+relative)
            owner_unchanged.append(relative)
        if relative.endswith(".py"):
            ast.parse(raw, filename=relative)
        project.append(dict(path=relative, bytes=len(raw), sha256=sha(raw),
                            git_blob=blob, commit=args.source_commit))
        bound.append(dict(path=str(args.work/relative), bytes=len(raw), sha256=sha(raw),
                          category="project"))
        destination = args.out/"project"/relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        helper.write_bytes_new(destination, raw)
    require(sha(found[PREFIX+"PROTOCOL_V2.json"]) == PROTOCOL_SHA, "same_one_bridge_protocol")
    for name, expected in RISK:
        path, relative = args.risk_source/name, "tools/cell_learning/"+name
        raw = path.read_bytes()
        require(sha(raw) == expected and raw == git(args.work, "show",
            "a73fdef1fe48b88b9affe115d74988acc121c34a:"+relative), "same_original_risk_module")
        bound.append(dict(path=str(path), bytes=len(raw), sha256=expected, category="risk-source"))
        helper.write_bytes_new(args.out/("risk-"+name), raw)
    risk_record_path = args.work/RISK_RECORD
    risk_raw = risk_record_path.read_bytes()
    require(sha(risk_raw) == "b4283772da2e5edf99be09960b37da69f8a37e714715e5af6d561620a74621c0",
            "original_existing_risk_record")
    risk_value = json.loads(risk_raw)
    for path, category in ((risk_record_path, "risk-record"), (Path(risk_value["path"]), "risk-db")):
        row = helper.file_record(path)
        if category == "risk-db":
            require(row["sha256"] == risk_value["sha256_before"]
                and row["bytes"] == risk_value["bytes"], "original_risk_database_unchanged")
        bound.append(dict(**row, category=category))
        helper.write_bytes_new(args.out/(category+".raw"), helper.checked_file(path, row))
    owner_build = retain_build("owner", args.owner_build_path, args.owner_pin,
                               args.out, bound, helper, require, sha)
    producer_build = retain_build("producer", args.producer_build_path, args.producer_pin,
                                  args.out, bound, helper, require, sha)
    require(len(bound) <= 1024 and len({row["path"] for row in bound}) == len(bound),
            "unique_complete_bridge_inputs")
    sources = dict(schema="hepta.ridge-feedback.bridge-sources.v1",
        repository=str(args.work), source_commit=args.source_commit, optimize=0,
        project_sources=project, runtime_static_python_sources=static_count,
        project_bound_files=len(found), declared_dynamic_loads=dynamic,
        unknown_dynamic_imports=[], excluded_optional_imports=optional,
        closure_scope="conservative static closure and first runtime import fence; not a claim of dynamic reachability",
        registered_controls=["B01"], protocol_sha256=PROTOCOL_SHA,
        owner_build_path=str(args.owner_build_path), owner_pin=str(args.owner_pin),
        producer_build_path=str(args.producer_build_path), producer_pin=str(args.producer_pin),
        owner_build=owner_build, producer_build=producer_build,
        original_owner_sources_byte_identical=owner_unchanged,
        all_sixteen_producer_files_byte_identical=producer_paths,
        risk_source_directory=str(args.risk_source), risk_input_record=str(risk_record_path),
        bound_files=bound, new_model_calls=0, new_controls=0)
    helper.write_json_new(args.out/"SOURCES.json", sources)
    sources_raw = (args.out/"SOURCES.json").read_bytes()
    invocation = ["/opt/homebrew/bin/python3", "-B", str(args.work/(PREFIX+"entry_v1.py")),
        "--sources", str(args.out/"SOURCES.json"), "--sources-sha256", sha(sources_raw),
        "--owner-build-path", str(args.owner_build_path), "--owner-pin", str(args.owner_pin),
        "--producer-build-path", str(args.producer_build_path), "--producer-pin", str(args.producer_pin),
        "--risk-source", str(args.risk_source), "--out", str(args.run_output/"qualification")]
    plan = dict(schema="hepta.ridge-feedback.bridge-invocation.v1",
        repository=str(args.work), source_commit=args.source_commit,
        sources=str(args.out/"SOURCES.json"), sources_sha256=sha(sources_raw),
        output=str(args.run_output), argv=invocation, cwd=str(args.work),
        environment={"PYTHONOPTIMIZE":"0", "PYTHONDONTWRITEBYTECODE":"1"},
        expected_cases=["B01"], maximum_native_predictions=6, maximum_rust_children=5,
        maximum_outer_api_methods=26, maximum_fresh_ridge_proposals=1,
        maximum_host_pairs=4, maximum_risk_snapshot_returns=9,
        automatic_retry=False, original_replays=0)
    helper.write_json_new(args.out/"INVOKE.json", plan)
    invoke_raw = (args.out/"INVOKE.json").read_bytes()
    require(all(" " not in str(path) for path in (args.work, args.out, args.run_output)),
            "literal_shell_paths")
    command = ("exec /opt/homebrew/bin/python3 -B "+str(args.work/(PREFIX+"run_v1.py"))
        +" --plan "+str(args.out/"INVOKE.json")+" --plan-sha256 "+sha(invoke_raw))
    start = dict(host="mac", cwd=str(args.work), command=command,
        env=plan["environment"], idempotency_key="f83-native-ridge-feedback-bridge-v1")
    helper.write_json_new(args.out/"START_COMMAND.json", start)
    for row in bound:
        helper.checked_file(row["path"], row)
    helper.write_json_new(args.out/"PREPARATION.json", dict(status="source_frozen_only",
        source_commit=args.source_commit, registered_controls=["B01"],
        static_project_files=len(project), total_bound_files=len(bound),
        original_owner_sources=len(owner_unchanged), original_producer_sources=len(producer_paths),
        actual_compiled_inputs=263+264, original_risk_ledger_reused=True,
        model_or_control_modules_imported=0, frozen_persistence_helpers_imported=True,
        new_compile_requests=0, model_calls=0, controls_executed=0,
        protocol_sha256=PROTOCOL_SHA, source_manifest_sha256=sha(sources_raw)))
    payload = []
    for path in sorted(args.out.rglob("*")):
        if path.is_dir():
            continue
        row = helper.file_record(path)
        row["archive_path"] = path.relative_to(args.out).as_posix()
        payload.append(row)
    helper.write_json_new(args.out/"ARCHIVE_MANIFEST.json", dict(
        schema="hepta.ridge-feedback.bridge-source-archive.v1", members=payload))
    archive_path = args.out/"SOURCES.zip"
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for row in payload:
            archive.writestr(row["archive_path"], helper.checked_file(row["path"], row))
        archive.writestr("ARCHIVE_MANIFEST.json", (args.out/"ARCHIVE_MANIFEST.json").read_bytes())
    with zipfile.ZipFile(archive_path) as archive:
        require(archive.testzip() is None and len(archive.infolist()) == len(payload)+1,
                "bridge_source_archive_inventory")
        for row in payload:
            raw = archive.read(row["archive_path"])
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "bridge_source_archive_bytes")
    index = dict(schema="hepta.ridge-feedback.bridge-freeze.v1",
        source_commit=args.source_commit, static_project_files=len(project),
        total_bound_files=len(bound), source_manifest=helper.file_record(args.out/"SOURCES.json"),
        invocation=helper.file_record(args.out/"INVOKE.json"),
        start_command=helper.file_record(args.out/"START_COMMAND.json"),
        source_archive=helper.file_record(archive_path),
        archive_manifest=helper.file_record(args.out/"ARCHIVE_MANIFEST.json"),
        archive_members=len(payload)+1, model_calls=0, controls_executed=0,
        actual_owner_pin=helper.file_record(args.owner_pin),
        actual_producer_pin=helper.file_record(args.producer_pin))
    helper.write_json_new(args.out/"INDEX.json", index)
    print(json.dumps(dict(index=helper.file_record(args.out/"INDEX.json"),
        source_manifest_sha256=sha(sources_raw), archive=index["source_archive"],
        model_calls=0, controls_executed=0), sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser()
    for name in ("work", "owner-build-path", "owner-pin", "producer-build-path",
                 "producer-pin", "risk-source", "out", "run-output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    try:
        freeze(args)
    except BaseException as error:
        if args.out.is_dir() and not (args.out/"FREEZE_FAILURE.json").exists():
            raw = (json.dumps(dict(status="failed", type=type(error).__name__, message=str(error),
                traceback=traceback.format_exc(), new_model_calls=0, controls_executed=0),
                sort_keys=True, indent=2)+"\n").encode()
            with (args.out/"FREEZE_FAILURE.json").open("xb") as handle:
                handle.write(raw)
                handle.flush()
                __import__("os").fsync(handle.fileno())
        raise


if __name__ == "__main__":
    main()
