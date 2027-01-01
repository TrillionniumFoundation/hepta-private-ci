"""Metadata-only build: literal contract extraction, AST, byte identities and exact argv."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

BASE = Path(__file__).resolve().parent
ACTUAL = Path("/tmp/ndu-bridge20-local-actual-ca8ebade3ce1-v1")
HOST = Path("/tmp/ndu-bridge20-local-launch-ca8ebade3ce1-v1")
REQUEST = "ndu-bridge20-local-ca8ebade3ce1-v1"


def raw_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False)
            + "\n").encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(name, value):
    raw = raw_json(value)
    path = BASE / name
    stream, first, first_tb = None, None, None
    try:
        stream = path.open("xb")
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as error:
        first, first_tb = error, error.__traceback__
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                if first is None:
                    first, first_tb = error, error.__traceback__
                else:
                    try:
                        first.add_note("metadata close secondary: " + type(error).__name__)
                    except BaseException:
                        pass
    if first is not None:
        raise first.with_traceback(first_tb)
    assert path.read_bytes() == raw
    return pin(raw)


def assigned(tree, name):
    nodes = [n.value for n in tree.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    assert len(nodes) == 1
    return nodes[0]


def main():
    assert not ACTUAL.exists() and not HOST.exists()
    stats = os.statvfs(BASE)
    assert stats.f_bavail * stats.f_frsize >= 134217728, "SOURCE_BUILD_FREE_SPACE_128_MIB"
    contract_path = BASE / "science/qualification_bridge20_v1/bridge20_fixtures.py"
    tree = ast.parse(contract_path.read_bytes(), filename=str(contract_path))
    factory = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "cases"]
    assert len(factory) == 1
    declarations = {}
    for node in factory[0].body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            declarations[node.targets[0].id] = node.value
    positive, invalid = declarations["positive"], declarations["invalid"]
    assert isinstance(positive, ast.List) and isinstance(invalid, ast.List)
    ids = [ast.literal_eval(row.elts[0]) for row in positive.elts + invalid.elts]
    errors = [None] * len(positive.elts) + [ast.literal_eval(row.elts[2]) for row in invalid.elts]
    assert len(positive.elts) == 8 and len(invalid.elts) == 12 and len(set(ids)) == 20
    normal = ["FIXED_INPUTS.json", "CANDIDATE_ORIGINALS_SEAL.json", "SUMMARY.json", "TERMINAL.json"]
    normal += [name + ".json" for name in ids] + ["CHECK_" + name + ".json" for name in ids]
    allowed = normal + ["FAILED.json"]
    assert len(normal) == 44 and len(set(allowed)) == 45
    writer = write("SCIENCE_WRITER_CONTRACT_V1.json", {
        "schema": "hepta.bridge20.literal-writer-contract.v1",
        "literal_source": {"path": str(contract_path.relative_to(BASE)), **pin(contract_path.read_bytes())},
        "case_ids": ids, "expected_errors": errors, "normal_names": sorted(normal),
        "allowed_names": sorted(allowed), "normal_scientific_files": 44,
        "literal_allowed_scientific_files": 45, "scientific_file_count_limit": 64,
        "qualification_imports": 0, "fixture_factory_calls": 0})
    scientific = json.loads((BASE / "basis/SCIENTIFIC_PACKET_IDENTITIES_V1.json").read_bytes())
    for row in scientific["files"]:
        assert pin((BASE / "science" / row["path"]).read_bytes()) == {
            "bytes": row["bytes"], "sha256": row["sha256"]}
    assert len(scientific["files"]) == 18
    limits_tree = ast.parse((BASE / "transport/route_support.py").read_bytes())
    definitions = {}
    for node in limits_tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                definitions[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    literal_limits = assigned(limits_tree, "LIMITS")
    assert isinstance(literal_limits, ast.Dict)
    limits = {}
    for key, value in zip(literal_limits.keys, literal_limits.values):
        limits[ast.literal_eval(key)] = definitions[value.id] if isinstance(value, ast.Name) else ast.literal_eval(value)
    rows, ast_rows, entries = [], [], 0
    for path in sorted(BASE.rglob("*")):
        entries += 1
        assert entries <= 512
        mode = path.lstat().st_mode
        assert stat.S_ISREG(mode) or stat.S_ISDIR(mode)
        if stat.S_ISDIR(mode):
            continue
        raw = path.read_bytes()
        name = path.relative_to(BASE).as_posix()
        assert len(raw) <= 4194304 and name.isascii() and len(name) <= 240
        rows.append({"path": name, **pin(raw)})
        if name.endswith(".py"):
            parsed = ast.parse(raw, filename=name)
            ast_rows.append({"path": name, "nodes": sum(1 for _ in ast.walk(parsed))})
    assert len(rows) <= 128 and sum(r["bytes"] for r in rows) < 900000
    freeze = write("SOURCE_FREEZE_V1.json", {
        "schema": "hepta.bridge20.transport-source-freeze.v1", "status": "SOURCE_ONLY",
        "files": rows, "files_count": len(rows), "bytes": sum(r["bytes"] for r in rows),
        "science_packet_blob": "54c0fe0d69bceca2b428bf46b2ad36f9efbb2847",
        "source_review_blob": "10cd7d3cd37b3854747d2dd45154924d5f521ce8"})
    environment = json.loads((BASE / "basis/LOCAL_ENVIRONMENT_BEFORE_V1.json").read_bytes())
    run = {
        "schema": "hepta.bridge20.local-run.v1", "request_id": REQUEST,
        "source_root": str(BASE / "science"), "actual_root": str(ACTUAL), "launch_root": str(HOST),
        "source_freeze": freeze,
        "science_freeze": pin((BASE / "science/qualification_bridge20_v1/BRIDGE20_SOURCE_FREEZE_V2.json").read_bytes()),
        "writer_contract": writer, "environment": environment, "limits": limits,
        "maximum_scientific_executions_all_routes": 1, "prior_scientific_executions": 0,
        "science_argv": [str(BASE / "science/qualification_bridge20_v1/qualify_bridge20.py"),
                        "--out", str(ACTUAL / "science")],
        "child_argv_prefix": [environment["python_executable"], "-B", "-I",
            str(BASE / "transport/science_child.py"), "--run", str(BASE / "RUN_V1.json"), "--run-sha256"],
        "delivery": {"archive_name": "BRIDGE20_COMPLETE_ORIGINALS_V1.zip",
            "archive_max_bytes": 12582912, "archive_payload_max_bytes": 10485760,
            "archive_member_cap": 192, "host_stream_cap_each": 131072,
            "source_static_cap_bytes": 1048576, "complete_archive_before_process_return": True,
            "library_upload_before_orchestration_yield": True,
            "library_identity_required_for_delivery_pass": True,
            "scientific_retry_after_delivery_failure": False, "whole_worker_cap_bytes": 25165824},
        "scientific_case_scope": {"candidate": 20, "positive": 8, "refusals": 12,
            "independent_exact_rows": 8, "independent_refusal_diagnostics": 12,
            "model_calls": 0, "training_calls": 0},
        "preferred_route_observation": "basis/CLOUD_EVALUATE_V1.json",
        "execution_requires_separate_positive_root_authorization": True}
    assert run["science_freeze"] == {"bytes": 11320,
        "sha256": "3aaf5d4e9569274b86805877426a0a9bd18f00f299732f0b4ca0728ff82f0461"}
    run_pin = write("RUN_V1.json", run)
    invocation = {"schema": "hepta.bridge20.local-invocation.v1",
        "executable": environment["python_executable"],
        "args": ["-B", "-I", str(BASE / "transport/CAPTURE_ONCE.py"), "--run", str(BASE / "RUN_V1.json"),
            "--run-sha256", run_pin["sha256"], "--authorization", str(BASE / "EXECUTION_AUTHORIZATION_V1.json"),
            "--authorization-sha256", "ROOT_AUTHORIZATION_SHA256_REQUIRED"],
        "cwd": str(BASE), "outer_seconds": 30, "maximum_invocations": 1,
        "post_terminal": "Save archive and receipt to Library within the same orchestration invocation."}
    inv_pin = write("LOCAL_INVOCATION_V1.json", invocation)
    receipt = write("BUILD_RECEIPT_V1.json", {
        "schema": "hepta.bridge20.metadata-build-receipt.v1", "passed": True,
        "source_freeze": freeze, "run": run_pin, "invocation": inv_pin,
        "writer_contract": writer, "python_ast_only": ast_rows,
        "metadata_builds": 1, "candidate_imports": 0, "fixture_calls": 0,
        "reference_calls": 0, "actual_root_exists": ACTUAL.exists(), "launch_root_exists": HOST.exists()})
    print(json.dumps({"passed": True, "source_freeze": freeze, "run": run_pin,
                      "invocation": inv_pin, "build_receipt": receipt}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
