"""Freeze the conservative project import closure without importing a model."""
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

PREFIX = "research/cell_federation/dynamic_circuit/feedback_gain/online_head_owner/"
RISK = (
    ("risk_budget_ledger.py", "de29fcd583cce4622fb073267f74531c766c5ab6d40ee850b950df7dd98de566"),
    ("sequential_utility.py", "9c0999b172030505562fb9d05f81bedd511e35970d2e7f4f6fdd40ce13a9d573"),
)
HELPER_SHA = "e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75"
PROTOCOL_SHA = "9ef7a5a422b62bba17c6fa43a51996df658e39dc9cfbc854afa33902fbb0a0e5"
OPTIONAL_SOURCE = "tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py"
OPTIONAL_SOURCE_SHA = "43355c46a635dce0973c44000d853f2c19cd19ac0340e17600bb2866aade3963"
RISK_RECORD = "research/cell_federation/memory_router_adapter/feedback/OWNER_RISK_INPUT_V1.json"
KNOWN_DYNAMIC = {
    PREFIX+"run_controls_v1.py": ("natural_compile_execution_v1.py", "host_natural_guard_v1.py"),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(work, *args):
    command = subprocess.run(["/usr/bin/git", *args], cwd=work, capture_output=True)
    require(command.returncode == 0, "git_read:"+command.stderr.decode(errors="replace")[:2048])
    return command.stdout


def closure(repository, roots):
    pending, found, dynamic, optional = list(roots), {}, [], []
    standard = set(sys.stdlib_module_names)|{"__future__", "__main__"}
    def include(module):
        if not module:
            return
        first = module.split(".")[0]
        if first in {"risk_budget_ledger", "sequential_utility"}:
            return
        if first in standard:
            return
        require(first in ("research", "tools"), "unregistered_external_import:"+module)
        parts = module.split(".")
        options = [repository/("/".join(parts)+".py"), repository/("/".join(parts)+"/__init__.py")]
        selected = [path for path in options if path.is_file()]
        require(len(selected) <= 1, "ambiguous_project_module:"+module)
        pending.extend(selected)
        for count in range(1, len(parts)):
            init = repository/("/".join(parts[:count])+"/__init__.py")
            if init.is_file():
                pending.append(init)
    while pending:
        path = pending.pop()
        relative = path.relative_to(repository).as_posix()
        if relative in found:
            continue
        require(len(found) < 256 and path.is_file() and not path.is_symlink(), "bounded_source_closure")
        raw = path.read_bytes()
        require(len(raw) <= 262144, "bounded_project_python_source")
        tree = ast.parse(raw, filename=str(path))
        found[relative] = raw
        module = relative[:-3].replace("/", ".")
        package = module.rsplit(".", 1)[0]
        excluded = set()
        if relative == OPTIONAL_SOURCE:
            require(sha(raw) == OPTIONAL_SOURCE_SHA, "exact_optional_native_source")
            functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                         and node.name == "compare_upstream"]
            require(len(functions) == 1, "exact_optional_comparison_function")
            imports = [node for node in ast.walk(functions[0])
                       if isinstance(node, (ast.Import, ast.ImportFrom))]
            require(len(imports) == 2
                and isinstance(imports[0], ast.Import) and imports[0].lineno == 556
                and [(row.name, row.asname) for row in imports[0].names] == [("torch", None)]
                and isinstance(imports[1], ast.ImportFrom) and imports[1].lineno == 557
                and imports[1].level == 0
                and imports[1].module == "tools.hcsn.direct_stem_20261227.upstream.model"
                and [(row.name, row.asname) for row in imports[1].names]
                    == [("affine_coefficients", None), ("renewal_scan", None)],
                "exact_two_forbidden_optional_imports")
            for node in imports:
                excluded.add(id(node))
                optional.append(dict(path=relative, source_sha256=sha(raw),
                    function="compare_upstream", line=node.lineno,
                    module="torch" if isinstance(node, ast.Import) else node.module,
                    runtime_policy="import rejected by first meta-path finder"))
        for node in ast.walk(tree):
            if id(node) in excluded:
                continue
            if isinstance(node, ast.Import):
                for alias in node.names:
                    include(alias.name)
            elif isinstance(node, ast.ImportFrom):
                parent = package.split(".")
                base = (".".join(parent[:len(parent)-node.level+1])
                        if node.level else "")
                if node.module:
                    base = base+"."+node.module if base else node.module
                include(base)
                for alias in node.names:
                    if alias.name != "*" and base:
                        child = base+"."+alias.name
                        child_path = repository/(child.replace(".", "/")+".py")
                        child_init = repository/(child.replace(".", "/")+"/__init__.py")
                        if child_path.is_file() or child_init.is_file():
                            include(child)
            elif isinstance(node, ast.Call):
                name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                if name == "__import__":
                    require(node.args and isinstance(node.args[0], ast.Constant)
                            and node.args[0].value in standard, "unknown_dynamic_import")
                elif name in ("import_module", "spec_from_file_location"):
                    require(relative in KNOWN_DYNAMIC and name == "spec_from_file_location",
                            "unknown_dynamic_loader:"+relative)
                    dynamic.append(dict(path=relative, line=node.lineno,
                        files=KNOWN_DYNAMIC[relative]))
        if relative in KNOWN_DYNAMIC:
            pending.extend(path.parent/name for name in KNOWN_DYNAMIC[relative])
    return found, dynamic, optional


def main():
    require(sys.flags.optimize == 0, "nonoptimized_source_freeze")
    parser = argparse.ArgumentParser()
    for name in ("work", "compiled-build", "build-pin", "risk-source", "out", "run-output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    require(all(value.is_absolute() for value in (args.work, args.compiled_build,
        args.build_pin, args.risk_source, args.out, args.run_output))
        and not args.out.exists() and not args.run_output.exists(), "new_absolute_freeze_scope")
    require(git(args.work, "rev-parse", "HEAD").decode().strip() == args.source_commit
            and not git(args.work, "status", "--porcelain").strip(), "clean_exact_source_head")
    helper_path = args.work/(PREFIX+"natural_compile_execution_v1.py")
    require(sha(helper_path.read_bytes()) == HELPER_SHA, "exact_source_persistence_helper")
    spec = importlib.util.spec_from_file_location("editable_freeze_persistence", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    args.out.mkdir(mode=0o700)
    roots = [args.work/(PREFIX+name) for name in ("control_entry_v1.py", "run_controls_v1.py")]
    found, dynamic, optional = closure(args.work, roots)
    runtime_static_count = len(found)
    for resource in ("CONTROL_PROTOCOL_V1.json", "CONTROL_SCOPE_V1.md",
                     "CONTROL_RUNNER_V1.md", "CLOSURE_AMENDMENT_V1.md", "freeze_controls_v1.py"):
        found[PREFIX+resource] = (args.work/(PREFIX+resource)).read_bytes()
    project, bound = [], []
    for relative, raw in sorted(found.items()):
        blob = git(args.work, "rev-parse", args.source_commit+":"+relative).decode().strip()
        require(raw == git(args.work, "cat-file", "blob", blob), "committed_project_source:"+relative)
        if relative.endswith(".py"):
            ast.parse(raw, filename=relative)
        project.append(dict(path=relative, bytes=len(raw), sha256=sha(raw),
                            git_blob=blob, commit=args.source_commit))
        bound.append(dict(path=str(args.work/relative), bytes=len(raw), sha256=sha(raw),
                          category="project"))
        destination = args.out/"project"/relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        helper.write_bytes_new(destination, raw)
    require(sha(found[PREFIX+"CONTROL_PROTOCOL_V1.json"]) == PROTOCOL_SHA, "original_three_control_protocol")
    for name, expected in RISK:
        path = args.risk_source/name
        raw = path.read_bytes()
        relative = "tools/cell_learning/"+name
        commit = "a73fdef1fe48b88b9affe115d74988acc121c34a"
        require(sha(raw) == expected and raw == git(args.work, "show", commit+":"+relative),
                "exact_existing_risk_module")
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
            require(row["sha256"] == risk_value["sha256_before"] and row["bytes"] == risk_value["bytes"],
                    "existing_ledger_not_changed")
        bound.append(dict(**row, category=category))
        helper.write_bytes_new(args.out/(category+".raw"), helper.checked_file(path, row))
    build_raw, pin_raw = args.compiled_build.read_bytes(), args.build_pin.read_bytes()
    build, pin = json.loads(build_raw), json.loads(pin_raw)
    require(build["schema"] == "hepta.editable-feedback.rust-build.v1"
            and build["status"] == "passed" and build["source_and_locks_unchanged"]
            and build["build"]["exit_code"] == 0 and build["build"]["terminal_confirmed"]
            and sha(build_raw) == pin["receipt_sha256"], "actual_successful_new_compiled_build")
    source_manifest_path = Path(build["source_manifest_path"])
    compiled_raw = source_manifest_path.read_bytes()
    require(sha(compiled_raw) == pin["source_manifest_sha256"], "actual_compiled_source_manifest")
    compiled = json.loads(compiled_raw)
    require(compiled["api_commit"] == "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
            and compiled["wrapper_commit"] == "02f076b5e348c1974af9ed8ee6f29d9100a7917d",
            "same_scientific_native_source")
    binary = Path(build["binary"]["path"])
    for path, category, destination in (
            (args.compiled_build, "compiled-build", "COMPILED_BUILD.json"),
            (args.build_pin, "build-pin", "BUILD_PIN.json"),
            (source_manifest_path, "compiled-manifest", "COMPILED_SOURCES.json"),
            (binary, "native-binary", "hepta-editable-feedback-builder")):
        row = helper.file_record(path)
        if category == "native-binary":
            require(row["bytes"] == pin["binary_bytes"] and row["sha256"] == pin["binary_sha256"],
                    "actual_compiled_binary_bytes")
        bound.append(dict(**row, category=category))
        helper.write_bytes_new(args.out/destination, helper.checked_file(path, row))
    for item in compiled["compiled_inputs"]:
        path = Path(compiled["leaf"])/item["path"]
        raw = helper.checked_file(path, item)
        bound.append(dict(path=str(path), bytes=len(raw), sha256=sha(raw), category="compiled-input"))
        destination = args.out/"compiled-inputs"/item["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        helper.write_bytes_new(destination, raw)
    helper_row = compiled["execution_helper"]
    bound.append(dict(**helper.file_record(helper_row["path"]), category="compiled-helper"))
    require(sha(Path(helper_row["path"]).read_bytes()) == helper_row["sha256"],
            "actual_compile_helper_retained")
    helper.write_bytes_new(args.out/"COMPILED_HELPER.py", helper.checked_file(helper_row["path"], helper_row))
    require(len(bound) <= 1024 and len({row["path"] for row in bound}) == len(bound),
            "unique_complete_frozen_inputs")
    sources = dict(schema="hepta.editable-feedback.control-sources.v1",
        repository=str(args.work), source_commit=args.source_commit, optimize=0,
        project_sources=project, runtime_static_python_sources=runtime_static_count,
        project_bound_files=len(found),
        declared_dynamic_loads=dynamic, unknown_dynamic_imports=[],
        excluded_optional_imports=optional,
        closure_scope="conservative static imports plus declared loaders except two exact forbidden lazy imports; first meta-path fence and actual sys.modules checked during qualification",
        registered_controls=["W01", "W02", "W03"], protocol_sha256=PROTOCOL_SHA,
        compiled_build=str(args.compiled_build), build_pin=str(args.build_pin),
        risk_source_directory=str(args.risk_source), risk_input_record=str(risk_record_path),
        bound_files=bound, new_model_calls=0, new_controls=0)
    helper.write_json_new(args.out/"SOURCES.json", sources)
    sources_raw = (args.out/"SOURCES.json").read_bytes()
    invocation = ["/opt/homebrew/bin/python3", "-B", str(args.work/(PREFIX+"control_entry_v1.py")),
        "--sources", str(args.out/"SOURCES.json"), "--sources-sha256", sha(sources_raw),
        "--compiled-build", str(args.compiled_build), "--build-pin", str(args.build_pin),
        "--risk-source", str(args.risk_source), "--out", str(args.run_output/"qualification")]
    plan = dict(schema="hepta.editable-feedback.control-invocation.v1",
        repository=str(args.work), source_commit=args.source_commit,
        sources=str(args.out/"SOURCES.json"), sources_sha256=sha(sources_raw),
        output=str(args.run_output), argv=invocation, cwd=str(args.work),
        environment={"PYTHONOPTIMIZE":"0", "PYTHONDONTWRITEBYTECODE":"1"},
        expected_cases=["W01", "W02", "W03"], maximum_native_predictions=9,
        maximum_rust_children=9, maximum_outer_api_methods=48,
        maximum_host_pairs=8, maximum_risk_snapshot_returns=25,
        automatic_retry=False, original_replays=0)
    helper.write_json_new(args.out/"INVOKE.json", plan)
    invoke_raw = (args.out/"INVOKE.json").read_bytes()
    require(all(" " not in str(path) for path in (args.work, args.out, args.run_output)),
            "literal_shell_paths")
    command = ("exec /opt/homebrew/bin/python3 -B "+str(args.work/(PREFIX+"run_controls_v1.py"))
        +" --plan "+str(args.out/"INVOKE.json")+" --plan-sha256 "+sha(invoke_raw))
    start = dict(host="mac", cwd=str(args.work), command=command,
        env=plan["environment"], idempotency_key="f83-editable-feedback-owner-controls-v1")
    helper.write_json_new(args.out/"START_COMMAND.json", start)
    for row in bound:
        helper.checked_file(row["path"], row)
    helper.write_json_new(args.out/"PREPARATION.json", dict(
        status="source_frozen_only", source_commit=args.source_commit,
        registered_controls=["W01", "W02", "W03"], static_project_files=len(project),
        total_bound_files=len(bound), original_risk_ledger_reused=True,
        model_or_control_modules_imported=0, frozen_persistence_helper_imported=True,
        compile_requests=0, model_calls=0, controls_executed=0,
        protocol_sha256=PROTOCOL_SHA, source_manifest_sha256=sha(sources_raw)))
    payload = []
    for path in sorted(args.out.rglob("*")):
        if path.is_dir():
            continue
        row = helper.file_record(path)
        row["archive_path"] = path.relative_to(args.out).as_posix()
        payload.append(row)
    helper.write_json_new(args.out/"ARCHIVE_MANIFEST.json", dict(
        schema="hepta.editable-feedback.control-source-archive.v1", members=payload))
    archive_path = args.out/"SOURCES.zip"
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for row in payload:
            archive.writestr(row["archive_path"], helper.checked_file(row["path"], row))
        archive.writestr("ARCHIVE_MANIFEST.json", (args.out/"ARCHIVE_MANIFEST.json").read_bytes())
    with zipfile.ZipFile(archive_path) as archive:
        require(archive.testzip() is None and len(archive.infolist()) == len(payload)+1,
                "source_archive_inventory")
        for row in payload:
            raw = archive.read(row["archive_path"])
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "source_archive_payload")
    index = dict(schema="hepta.editable-feedback.control-freeze.v1",
        source_commit=args.source_commit, static_project_files=len(project),
        total_bound_files=len(bound), source_manifest=helper.file_record(args.out/"SOURCES.json"),
        invocation=helper.file_record(args.out/"INVOKE.json"),
        start_command=helper.file_record(args.out/"START_COMMAND.json"),
        source_archive=helper.file_record(archive_path),
        archive_manifest=helper.file_record(args.out/"ARCHIVE_MANIFEST.json"),
        archive_members=len(payload)+1, model_calls=0, controls_executed=0,
        actual_compiled_build=helper.file_record(args.compiled_build),
        actual_build_pin=helper.file_record(args.build_pin))
    helper.write_json_new(args.out/"INDEX.json", index)
    print(json.dumps(dict(index=helper.file_record(args.out/"INDEX.json"),
        source_manifest_sha256=sha(sources_raw), archive=index["source_archive"],
        model_calls=0, controls_executed=0), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
