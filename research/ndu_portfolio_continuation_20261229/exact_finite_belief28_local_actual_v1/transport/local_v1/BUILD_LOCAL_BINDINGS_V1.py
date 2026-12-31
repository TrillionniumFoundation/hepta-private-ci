"""Create local RUN and static bindings; never import or invoke qualification code."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys

ROOT = Path(__file__).resolve(strict=True).parent
RESTORED = ROOT.parent / "restored_belief28_v1"
SOURCE = RESTORED / "qualification_v2"
PRIOR = RESTORED / "actions_transport_v2"
ACTUAL = ROOT.parent / "execution" / "belief28_actual_local_v1"
NAMES = ("actions_guard.py", "actions_driver.py", "actions_io.py", "actions_child.py",
         "actions_metadata.py", "completion_supervisor.py", "local_common.py",
         "local_guard.py", "local_driver.py", "local_outer.py")
INHERITED = NAMES[:6]


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def put(name, value, raw_text=False):
    raw = value.encode("utf-8") if raw_text else (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode()
    path = ROOT / name
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise ValueError("WRITE_READBACK:" + name)
    return identity(path)


def main():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("STATIC_BINDING_20S")))
    signal.alarm(20)
    original_manifest = json.loads((RESTORED / "SOURCE_RESTORATION_EXPECTED_V1.json").read_bytes())
    original_before = {}
    for row in original_manifest["files"]:
        path = RESTORED / row["path"]
        actual = identity(path)
        if actual != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("RESTORED_ORIGINAL_IDENTITY:" + row["path"])
        original_before[row["path"]] = actual
    if ACTUAL.exists():
        raise ValueError("ACTUAL_ALREADY_EXISTS")
    ACTUAL.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in ("SOURCE_FREEZE_V2.json", "SOURCE_LOCATIONS_V2.json",
                 "AUTHOR_STATIC_REVIEW_V2.json", "QUALIFICATION_CANDIDATE_V2.json"):
        if (SOURCE / name).exists():
            raise ValueError("ACTUAL_METADATA_ALREADY_EXISTS")
    sources = {}
    import_rows = []
    for name in NAMES:
        raw = (ROOT / name).read_bytes()
        sources[name] = identity(ROOT / name)
        tree = ast.parse(raw, filename=name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    raise ValueError("UNEXPECTED_RELATIVE_TRANSPORT_IMPORT")
                modules = [node.module]
            else:
                continue
            for module in modules:
                if module.split(".")[0] not in sys.stdlib_module_names and module + ".py" not in NAMES:
                    raise ValueError("TRANSPORT_IMPORT_NOT_CLOSED:" + module)
                import_rows.append({"file": name, "line": node.lineno, "module": module})
    parent_map = []
    for name in INHERITED:
        if (ROOT / name).read_bytes() != (PRIOR / name).read_bytes():
            raise ValueError("INHERITED_SOURCE_CHANGED:" + name)
        parent_map.append({"local": name, "prior": str(PRIOR / name),
                           "unchanged": True, **sources[name]})
    old = (PRIOR / "actions_driver.py").read_text().splitlines(keepends=True)
    new = (ROOT / "local_driver.py").read_text().splitlines(keepends=True)
    patch = "".join(difflib.unified_diff(old, new,
        fromfile="actions_v2/actions_driver.py", tofile="local_v1/local_driver.py"))
    patch_pin = put("LOCAL_DRIVER_REVISION_V1.patch", patch, True)
    put("PARENT_SOURCE_MAP_V1.json", {
        "schema": "hepta.belief28.local-parent-map.v1",
        "exact_inherited": parent_map, "derived_driver_patch": patch_pin,
        "new_files": ["local_common.py", "local_guard.py", "local_outer.py"],
        "inactive_preserved_entrypoints": ["actions_guard.main", "actions_driver.run_once"],
        "metadata_freezer_executions": 0, "scientific_executions": 0})
    run = json.loads((PRIOR / "RUN_TEMPLATE_V2.json").read_bytes())
    run.update(schema="hepta.belief28.local-run.v1",
               status="FINAL_REVIEW_CANDIDATE_NO_EXECUTION_AUTHORIZATION",
               request_id="ndu-exact-belief28-actual-local-ca8ebade3ce1-v1",
               execution_route="local_executor", actions_activation=False,
               source_gate_status="ROOT_ACCEPTED",
               source_gate_scope="qualification source only; separate ROOT local authorization required",
               transport_root=str(ROOT), actual_root=str(ACTUAL),
               selected_cpu=0, transport_files=sources,
               normal_inclusive_artifact_file_count=128,
               inner_normal_file_count=125, outer_additional_files=3,
               host_tool_text_reserved_bytes=131072,
               outer_artifact_bytes_limit=33554432-131072,
               local_retention_deadline_seconds=108,
               outer_supervisor_wait_until_seconds=112,
               outer_alarm_seconds=117, final_success_deadline_seconds=120)
    run["science"]["source_root"] = str(SOURCE)
    run["metadata_stage"]["expected_freeze_file"]["path"] = str(PRIOR / "EXPECTED_SOURCE_FREEZE_BYTES_V2.json")
    run["python_binary"] = {"path": str(Path(sys.executable).resolve()),
                            **identity(Path(sys.executable).resolve())}
    run["external_timeout_binary"] = {"path": "/usr/bin/timeout",
                                      **identity(Path("/usr/bin/timeout"))}
    if (run["python_binary"]["bytes"] != 13363368
            or run["python_binary"]["sha256"] != "ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"):
        raise ValueError("OBSERVED_PYTHON_CHANGED")
    required = [
        ("root_qualification_delta", SOURCE / "reviews/ROOT_QUALIFICATION_DELTA_REVIEW_V2.json"),
        ("actions_v2_peer", RESTORED / "reviews/INDEPENDENT_TRANSPORT_DELTA_REVIEW_V2.json"),
        ("actions_v2_mechanical", RESTORED / "reviews/MECHANICAL_DELTA_REVIEW_V2.json"),
        ("actions_v2_review_manifest", RESTORED / "reviews/REVIEW_MANIFEST_V2.json"),
        ("actions_v2_source_freeze", PRIOR / "TRANSPORT_SOURCE_FREEZE_V2.json"),
        ("expected_metadata_not_actual", PRIOR / "EXPECTED_SOURCE_FREEZE_BYTES_V2.json"),
        ("exact_source_restoration", RESTORED / "SOURCE_RESTORATION_RECEIPT_V1.json"),
        ("qualification_publication", RESTORED / "publication/SOURCE_PUBLICATION_RECEIPT_V2.json"),
        ("local_environment_observation", ROOT / "LOCAL_ENVIRONMENT_OBSERVATION_V1.json"),
        ("hepta_dispatch_refusal", ROOT / "HEPTA_UNAVAILABLE_OBSERVATION_V1.json")]
    run["prerequisite_files"] = [{"role": role, "path": str(path), **identity(path)}
                                 for role, path in required]
    run_pin = put("LOCAL_RUN_V1.json", run)
    authorization = {"schema": "hepta.belief28.local-execution-authorization.v1",
                     "authorized": False, "request_id": run["request_id"],
                     "run": run_pin, "maximum_scientific_executions": 1,
                     "caps": run["caps"],
                     "status": "TEMPLATE_ONLY_REQUIRES_INDEPENDENT_ROOT_FINAL_GATE"}
    put("LOCAL_EXECUTION_AUTHORIZATION_TEMPLATE_V1.json", authorization)
    invocation = {
        "schema": "hepta.belief28.local-invocation-template.v1",
        "status": "NOT_AUTHORIZED", "execution_key": run["request_id"],
        "cwd": str(ROOT), "environment": {"PYTHONDONTWRITEBYTECODE": "1"},
        "argv": ["/usr/bin/timeout", "--signal=KILL", "120s", run["python_binary"]["path"],
                 "-I", "-B", str(ROOT / "local_outer.py"),
                 "--run", str(ROOT / "LOCAL_RUN_V1.json"),
                 "--run-sha256", run_pin["sha256"],
                 "--authorization", str(ROOT / "LOCAL_EXECUTION_AUTHORIZATION_V1.json"),
                 "--authorization-sha256", None],
        "unfilled_fields": ["ROOT authorization byte identity"],
        "maximum_scientific_executions": 1, "scientific_executions_so_far": 0,
        "metadata_freezer_executions_so_far": 0, "fresh_actual_root": str(ACTUAL),
        "all_route_scientific_executions": 0, "unknown_jobs_touched": False}
    invocation_pin = put("LOCAL_INVOCATION_TEMPLATE_V1.json", invocation)
    frozen_names = list(NAMES) + ["PROTOCOL_V1_ZH.md", "LOCAL_ENVIRONMENT_OBSERVATION_V1.json",
        "HEPTA_UNAVAILABLE_OBSERVATION_V1.json", "LOCAL_DRIVER_REVISION_V1.patch",
        "PARENT_SOURCE_MAP_V1.json", "BUILD_LOCAL_BINDINGS_V1.py"]
    freeze = {"schema": "hepta.belief28.local-transport-source-freeze.v1",
              "status": "SOURCE_ONLY_NOT_EXECUTED", "files": [
                  {"path": name, **identity(ROOT / name)} for name in sorted(frozen_names)],
              "runtime_python_files": 10, "science_originals_unchanged": 43,
              "metadata_freezer_executions": 0, "scientific_executions": 0}
    freeze_pin = put("SOURCE_FREEZE_V1.json", freeze)
    original_after = {name: identity(RESTORED / name) for name in original_before}
    if original_after != original_before:
        raise ValueError("ORIGINALS_CHANGED_BY_STATIC_BUILD")
    candidate = {"schema": "hepta.belief28.local-transport-candidate.v1",
                 "status": "SOURCE_ONLY_FINAL_RUN_REVIEW_REQUIRED",
                 "source_freeze": freeze_pin, "run": run_pin, "invocation": invocation_pin,
                 "runtime_ast_files": 10, "imports": import_rows,
                 "originals_before_after_equal": True, "originals": original_before,
                 "actual_root_exists": ACTUAL.exists(),
                 "normal_artifact_files": 128, "inner_artifact_files": 125,
                 "metadata_freezer_executions": 0, "candidate_imports": 0,
                 "scientific_executions": 0, "actions_activation": 0}
    candidate_pin = put("SOURCE_CANDIDATE_V1.json", candidate)
    signal.alarm(0)
    print(json.dumps({"root": str(ROOT), "run": run_pin, "freeze": freeze_pin,
                      "candidate": candidate_pin, "invocation_template": invocation_pin,
                      "runtime_ast_files": 10, "originals": len(original_before),
                      "metadata_and_science": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
