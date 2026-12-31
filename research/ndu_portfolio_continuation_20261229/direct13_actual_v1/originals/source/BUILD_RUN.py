"""Metadata-only build: literal contract extraction, AST, byte identities and exact argv."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

BASE = Path(__file__).resolve().parent
ACTUAL = Path("/tmp/ndu-direct13-local-actual-ca8ebade3ce1-v1")
HOST = Path("/tmp/ndu-direct13-local-launch-ca8ebade3ce1-v1")
REQUEST = "ndu-direct13-local-ca8ebade3ce1-v1"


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
    science = BASE / "science"
    scientific = json.loads((BASE / "basis/SCIENTIFIC_PACKET_IDENTITIES_V1.json").read_bytes())
    assert len(scientific["files"]) == 25
    for row in scientific["files"]:
        assert pin((science / row["path"]).read_bytes()) == {
            "bytes": row["bytes"], "sha256": row["sha256"]}
    entry = science / "qualification_direct13_v1/qualify_direct13.py"
    entry_tree = ast.parse(entry.read_bytes(), filename=str(entry))
    source_names = ast.literal_eval(assigned(entry_tree, "SOURCE_FILES"))
    assert len(source_names) == len(set(source_names)) == 13
    active = [{"path": name, **pin((science / name).read_bytes())} for name in source_names]
    encoded = json.dumps({"schema": "hepta.direct-ndu-direct13-source.v1", "files": active},
                         sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    generation = hashlib.sha256(encoded).hexdigest()
    assert generation == "b481cc991d1708c6cab166088bd4bb748db59dca3f08c51eec9d6d318f450a05"
    checker_tree = ast.parse((BASE / "transport/result_checks.py").read_bytes())
    ids = ast.literal_eval(assigned(checker_tree, "CASE_IDS"))
    assert ids == ("C01", "C02", "C03", "C04", "C05", "C06A", "C06B",
                   "C07", "C08", "C09", "C10", "C11", "C12", "C13")
    fixture_path = science / "qualification_direct13_v1/direct13_fixtures.py"
    fixture_tree = ast.parse(fixture_path.read_bytes())
    calls = [n for n in ast.walk(fixture_tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name) and n.func.id == "_case"]
    constant_ids = [n.args[0].value for n in calls
                    if isinstance(n.args[0], ast.Constant)]
    dynamic_ids = [n.args[0] for n in calls if not isinstance(n.args[0], ast.Constant)]
    assert set(constant_ids) == set(ids) - {"C06A", "C06B"}
    assert len(constant_ids) == 12 and len(dynamic_ids) == 1
    dynamic = dynamic_ids[0]
    assert isinstance(dynamic, ast.BinOp) and isinstance(dynamic.op, ast.Add)
    assert ast.literal_eval(dynamic.left) == "C06" and isinstance(dynamic.right, ast.Name)
    assert dynamic.right.id == "suffix"
    loops = [n for n in ast.walk(fixture_tree) if isinstance(n, ast.For)
             and isinstance(n.target, ast.Tuple)
             and isinstance(n.target.elts[0], ast.Name) and n.target.elts[0].id == "suffix"]
    assert len(loops) == 1
    assert [x[0] for x in ast.literal_eval(loops[0].iter)] == ["A", "B"]
    targets = ast.literal_eval(assigned(fixture_tree, "REFERENCE_TARGETS"))
    assert len(targets) == 13 and [x[0] for x in targets] == [
        "Q" + str(i).zfill(2) for i in range(1, 14)]
    writer = write("SCIENCE_WRITER_CONTRACT_V1.json", {
        "schema": "hepta.direct13.literal-writer-contract.v1",
        "case_ids": list(ids), "active_sources": active,
        "source_generation": generation, "reference_targets": targets,
        "normal_top_names": sorted(ast.literal_eval(assigned(checker_tree, "TOP"))),
        "dynamic_case_files": "Four fixed files, contiguous retained event pins and declared fault intent",
        "normal_scientific_files_upper_bound": 352, "failure_files_upper_bound": 353,
        "scientific_file_count_limit": 512, "normal_file_byte_cap": 524288,
        "failure_file_byte_cap": 1048576, "scientific_byte_cap": 16777216,
        "failure_reserve_bytes": 1048576, "actual_count_is_not_assumed_equal_to_upper_bound": True,
        "fixture_source": {"path": str(fixture_path.relative_to(BASE)), **pin(fixture_path.read_bytes())},
        "qualification_imports": 0, "fixture_factory_calls": 0})
    limits_tree = ast.parse((BASE / "transport/route_support.py").read_bytes())
    definitions = {}
    for node in limits_tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                definitions[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    literal_limits = assigned(limits_tree, "LIMITS")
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
        assert len(raw) <= 2097152 and name.isascii() and len(name) <= 240
        rows.append({"path": name, **pin(raw)})
        if name.endswith(".py"):
            parsed = ast.parse(raw, filename=name)
            ast_rows.append({"path": name, "nodes": sum(1 for _ in ast.walk(parsed))})
    assert len(rows) <= 128 and sum(r["bytes"] for r in rows) < 1800000
    freeze = write("SOURCE_FREEZE_V1.json", {
        "schema": "hepta.direct13.transport-source-freeze.v1", "status": "SOURCE_ONLY",
        "files": rows, "files_count": len(rows), "bytes": sum(r["bytes"] for r in rows),
        "science_packet_blob": "052f38f27dff27a4ae2d5691f6b0e262ebff3551",
        "source_review_blob": "8f3042323c57bbab41ec3b95d2e5b5f4c2837ab4"})
    environment = json.loads((BASE / "basis/LOCAL_ENVIRONMENT_BEFORE_V1.json").read_bytes())
    run = {
        "schema": "hepta.direct13.local-run.v1", "request_id": REQUEST,
        "source_root": str(science), "actual_root": str(ACTUAL), "launch_root": str(HOST),
        "source_freeze": freeze, "science_freeze": pin((science / "FREEZE_V2.json").read_bytes()),
        "science_generation": generation, "writer_contract": writer,
        "environment": environment, "limits": limits,
        "maximum_scientific_executions_all_routes": 1, "prior_scientific_executions": 0,
        "science_argv": [str(entry), "--out", str(ACTUAL / "science"),
                        "--expected-source-generation", generation],
        "child_argv_prefix": [environment["python_executable"], "-B", "-I",
            str(BASE / "transport/science_child.py"), "--run", str(BASE / "RUN_V1.json"), "--run-sha256"],
        "delivery": {"archive_name": "DIRECT13_COMPLETE_ORIGINALS_V1.zip",
            "archive_max_bytes": 41943040, "archive_payload_max_bytes": 37748736,
            "archive_member_cap": 704, "host_stream_cap_each": 2097152,
            "source_static_cap_bytes": 2097152, "complete_archive_before_process_return": True,
            "library_upload_before_orchestration_yield": True,
            "library_identity_required_for_delivery_pass": True,
            "scientific_retry_after_delivery_failure": False, "whole_worker_cap_bytes": 83886080},
        "scientific_case_scope": {"groups": 13, "public_calls": 14,
            "expected_evaluation_entries": 24, "expected_completed": 21,
            "hard_evaluation_entries": 79, "reference_calls": 13,
            "reference_returns": 12, "reference_stops": 1,
            "model_calls": 0, "training_on_natural_inputs": 0},
        "preferred_route_observation": "basis/CLOUD_EVALUATE_V1.json",
        "local_numpy_import_observation": "basis/ENVIRONMENT_OBSERVATION_V2.json",
        "execution_requires_separate_positive_root_authorization": True}
    assert run["science_freeze"] == {"bytes": 7717,
        "sha256": "8ff72b76bc5fd728dda638ac76b0102c36d1ca1d9dc62be376c30c2069c74dce"}
    run_pin = write("RUN_V1.json", run)
    invocation = {"schema": "hepta.direct13.local-invocation.v1",
        "executable": environment["python_executable"],
        "args": ["-B", "-I", str(BASE / "transport/CAPTURE_ONCE.py"), "--run", str(BASE / "RUN_V1.json"),
            "--run-sha256", run_pin["sha256"], "--authorization", str(BASE / "EXECUTION_AUTHORIZATION_V1.json"),
            "--authorization-sha256", "ROOT_AUTHORIZATION_SHA256_REQUIRED"],
        "cwd": str(BASE), "outer_seconds": 120, "maximum_invocations": 1,
        "post_terminal": "Save archive and receipt to Library within the same orchestration invocation."}
    inv_pin = write("LOCAL_INVOCATION_V1.json", invocation)
    receipt = write("BUILD_RECEIPT_V1.json", {
        "schema": "hepta.direct13.metadata-build-receipt.v1", "passed": True,
        "source_freeze": freeze, "run": run_pin, "invocation": inv_pin,
        "writer_contract": writer, "python_ast_only": ast_rows,
        "metadata_builds": 1, "candidate_imports": 0, "fixture_calls": 0,
        "reference_calls": 0, "actual_root_exists": ACTUAL.exists(), "launch_root_exists": HOST.exists()})
    print(json.dumps({"passed": True, "source_freeze": freeze, "run": run_pin,
                      "invocation": inv_pin, "build_receipt": receipt}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
