"""Metadata-only build: literal contract extraction, AST, byte identities and exact argv."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

BASE = Path(__file__).resolve().parent
ACTUAL = Path("/tmp/ndu-tv24-local-actual-ca8ebade3ce1-v1")
HOST = Path("/tmp/ndu-tv24-local-launch-ca8ebade3ce1-v1")
REQUEST = "ndu-tv24-local-ca8ebade3ce1-v1"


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
    contract_path = BASE / "science/qualification_tv24_v1/tv24_fixtures.py"
    tree = ast.parse(contract_path.read_bytes(), filename=str(contract_path))
    factory = [n for n in tree.body if isinstance(n, ast.FunctionDef)
               and n.name == "specifications"]
    assert len(factory) == 1
    positive = sorted([n for n in ast.walk(factory[0]) if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name) and n.func.id == "positive"], key=lambda n:n.lineno)
    positive_ids = [ast.literal_eval(n.args[0]) for n in positive]
    changes = [n.value for n in factory[0].body if isinstance(n, ast.Assign)
        and any(isinstance(v, ast.Name) and v.id == "changes" for v in n.targets)]
    assert len(changes) == 1 and isinstance(changes[0], ast.List)
    negative_ids = [ast.literal_eval(n.elts[0]) for n in changes[0].elts]
    errors = [None] * 10
    for row in changes[0].elts:
        call = row.elts[1]
        assert isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "dict"
        override = [ast.literal_eval(k.value) for k in call.keywords if k.arg == "expected"]
        assert len(override) <= 1
        errors.append(override[0] if override else "ValueError")
    ids = positive_ids + negative_ids
    assert positive_ids == ["P%02d" % i for i in range(1,11)]
    assert negative_ids == ["R%02d" % i for i in range(1,15)]
    dimensions = []
    for call in positive:
        counts = call.args[1]
        if isinstance(counts, ast.Tuple):
            dimensions.append(len(counts.elts))
        else:
            assert isinstance(counts, ast.BinOp) and isinstance(counts.op, ast.Mult)
            assert isinstance(counts.left, ast.Tuple)
            dimensions.append(len(counts.left.elts) * ast.literal_eval(counts.right))
    assert dimensions == [1,2,2,3,4,4,4,2,2,256]
    group_counts = {name:{1:1,2:4,3:36,4:816}[dimension]
                    for name,dimension in zip(positive_ids[:9],dimensions[:9])}
    batch_counts = {name:(count+63)//64 for name,count in group_counts.items()}
    assert sum(group_counts.values()) == 2501 and sum(batch_counts.values()) == 45
    normal = ["SOURCE_BEFORE.json","SOURCE_AFTER.json","ENVIRONMENT.json",
        "FIXTURE_SPECIFICATIONS.json","CANDIDATE_SEAL.json","REFERENCE_SUMMARY.json",
        "QUALIFICATION.json","ORIGINALS.json","COMPLETE.json"]
    normal += [name+suffix for name in ids for suffix in ("_INTENT.json","_OUTCOME.json")]
    normal += [name+suffix for name in positive_ids
               for suffix in ("_REFERENCE_INTENT.json","_REFERENCE_OUTCOME.json")]
    normal += [name+"_VERTICES_%02d.json"%i for name,n in batch_counts.items() for i in range(n)]
    allowed = normal + ["SOURCE_AFTER_FAILURE.json","FAILED.json"]
    assert len(normal) == len(set(normal)) == 122 and len(set(allowed)) == 124
    peer_map = json.loads((BASE/"basis/INDEPENDENT_WRITER_MAP_V1.json").read_bytes())
    assert sorted(normal) == peer_map["normal_files"]
    assert sorted(allowed) == peer_map["allowed_fixed_plan_files"]
    generation = json.loads((BASE/"science/SOURCE_GENERATION_V2.json").read_bytes())
    encoded = json.dumps(generation["payload"],sort_keys=True,ensure_ascii=True,
                         separators=(",",":")).encode()
    assert hashlib.sha256(encoded).hexdigest() == generation["generation"]
    assert generation["generation"] == "a30785d1d907b075e2bdcd2af7c41d8111414e5fa0fba52f0fdb54369c9d48d3"
    for row in generation["payload"]["files"]:
        assert pin((BASE/"science"/row["path"]).read_bytes()) == {
            "bytes":row["bytes"],"sha256":row["sha256"]}
    writer = write("SCIENCE_WRITER_CONTRACT_V1.json", {
        "schema":"hepta.tv24.literal-writer-contract.v1",
        "literal_source":{"path":str(contract_path.relative_to(BASE)),**pin(contract_path.read_bytes())},
        "case_ids":ids,"expected_errors":errors,"normal_names":sorted(normal),
        "allowed_names":sorted(allowed),"normal_scientific_files":122,
        "literal_allowed_scientific_files":124,"scientific_file_count_limit":128,
        "pre_self_originals_entries":120,"batch_counts":batch_counts,"group_counts":group_counts,
        "active_sources":generation["payload"]["files"],"source_generation":generation["generation"],
        "qualification_imports":0,"fixture_factory_calls":0})
    scientific = json.loads((BASE / "basis/SCIENTIFIC_PACKET_IDENTITIES_V1.json").read_bytes())
    for row in scientific["files"]:
        assert pin((BASE / "science" / row["path"]).read_bytes()) == {
            "bytes": row["bytes"], "sha256": row["sha256"]}
    assert len(scientific["files"]) == 23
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
    assert len(rows) <= 90 and sum(r["bytes"] for r in rows) < 1800000
    freeze = write("SOURCE_FREEZE_V1.json", {
        "schema": "hepta.tv24.transport-source-freeze.v1", "status": "SOURCE_ONLY",
        "files": rows, "files_count": len(rows), "bytes": sum(r["bytes"] for r in rows),
        "science_packet_blob": "80ecc108f98c03b6c0b21205a49bb48f2994ef6d",
        "source_review_blob": "836fc364c9c2b242c64494e289af7447062681f5"})
    environment = json.loads((BASE / "basis/LOCAL_ENVIRONMENT_BEFORE_V1.json").read_bytes())
    run = {
        "schema": "hepta.tv24.local-run.v1", "request_id": REQUEST,
        "source_root": str(BASE / "science"), "actual_root": str(ACTUAL), "launch_root": str(HOST),
        "source_freeze": freeze,
        "science_freeze": pin((BASE / "science/FREEZE_V2.json").read_bytes()),
        "writer_contract": writer, "environment": environment, "limits": limits,
        "science_generation": generation["generation"],
        "maximum_scientific_executions_all_routes": 1, "prior_scientific_executions": 0,
        "science_argv": [str(BASE / "science/qualification_tv24_v1/qualify_tv24.py"),
                        "--out", str(ACTUAL / "science"), "--expected-source-generation", generation["generation"]],
        "child_argv_prefix": [environment["python_executable"], "-B", "-I",
            str(BASE / "transport/science_child.py"), "--run", str(BASE / "RUN_V1.json"), "--run-sha256"],
        "delivery": {"archive_name": "TV24_COMPLETE_ORIGINALS_V1.zip",
            "archive_max_bytes": 20971520, "archive_payload_max_bytes": 18874368,
            "archive_member_cap": 272, "host_stream_cap_each": 1048576,
            "source_static_cap_bytes": 2097152, "complete_archive_before_process_return": True,
            "library_upload_before_orchestration_yield": True,
            "library_identity_required_for_delivery_pass": True,
            "scientific_retry_after_delivery_failure": False, "whole_worker_cap_bytes": 41943040},
        "scientific_case_scope": {"candidate": 24, "positive": 10, "refusals": 14,
            "independent_references": 10, "active_set_groups": 2501,
            "vertex_batches": 45, "mass_transfer_moves": 510,
            "reference_checkpoint_attempts": 10534, "candidate_checkpoint_cap": 7344,
            "model_calls": 0, "training_calls": 0},
        "preferred_route_observation": "basis/ROUTE_SCOPE_V1.json",
        "execution_requires_separate_positive_root_authorization": True}
    assert run["science_freeze"] == {"bytes":14925,"sha256":"cf17d039369b2de53805dc92ec654feb65745689cb9952930c0a97a4bdd1b329"}
    run_pin = write("RUN_V1.json", run)
    invocation = {"schema": "hepta.tv24.local-invocation.v1",
        "executable": environment["python_executable"],
        "args": ["-B", "-I", str(BASE / "transport/CAPTURE_ONCE.py"), "--run", str(BASE / "RUN_V1.json"),
            "--run-sha256", run_pin["sha256"], "--authorization", str(BASE / "EXECUTION_AUTHORIZATION_V1.json"),
            "--authorization-sha256", "ROOT_AUTHORIZATION_SHA256_REQUIRED"],
        "cwd": str(BASE), "outer_seconds": 60, "maximum_invocations": 1,
        "post_terminal": "Save archive and receipt to Library within the same orchestration invocation."}
    inv_pin = write("LOCAL_INVOCATION_V1.json", invocation)
    receipt = write("BUILD_RECEIPT_V1.json", {
        "schema": "hepta.tv24.metadata-build-receipt.v1", "passed": True,
        "source_freeze": freeze, "run": run_pin, "invocation": inv_pin,
        "writer_contract": writer, "python_ast_only": ast_rows,
        "metadata_builds": 1, "candidate_imports": 0, "fixture_calls": 0,
        "reference_calls": 0, "actual_root_exists": ACTUAL.exists(), "launch_root_exists": HOST.exists()})
    print(json.dumps({"passed": True, "source_freeze": freeze, "run": run_pin,
                      "invocation": inv_pin, "build_receipt": receipt}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
