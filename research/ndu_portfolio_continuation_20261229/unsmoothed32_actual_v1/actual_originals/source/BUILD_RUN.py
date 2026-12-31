"""Metadata only: exact91 originals, AST literal lists and fresh concrete run."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

BASE = Path(__file__).resolve().parent
ACTUAL = Path("/home/alex/.local/share/ndu-unsmoothed32-pocket4-actual-ca8ebade3ce1-v1")
HOST = Path("/home/alex/.local/share/ndu-unsmoothed32-pocket4-launch-ca8ebade3ce1-v1")
REQUEST = "ndu-unsmoothed32-pocket4-ca8ebade3ce1-v1"
GENERATED = ("SCIENCE_WRITER_CONTRACT_V1.json", "SOURCE_FREEZE_V1.json",
             "RUN_V1.json", "H_INVOCATION_V1.json", "BUILD_RECEIPT_V1.json")


def raw_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    mode = path.lstat()
    if not stat.S_ISREG(mode.st_mode) or mode.st_size > 4194304:
        raise ValueError("BOUNDED_REGULAR_SOURCE")
    data = path.read_bytes()
    if len(data) != mode.st_size:
        raise ValueError("SOURCE_SIZE_CHANGED")
    return data


def write(name, value):
    data = raw_json(value)
    path = BASE / name
    stream = primary = traceback = None
    try:
        stream = path.open("xb")
        written = stream.write(data)
        if written != len(data):
            raise OSError("METADATA_SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as error:
        primary, traceback = error, error.__traceback__
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                if primary is None:
                    primary, traceback = error, error.__traceback__
                else:
                    try:
                        primary.add_note("metadata close secondary: " + type(error).__name__)
                    except BaseException:
                        pass
    if primary is not None:
        raise primary.with_traceback(traceback)
    assert read(path) == data
    return pin(data)


def assigned(tree, name):
    values = [node.value for node in tree.body if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)]
    assert len(values) == 1, name
    return values[0]


def main():
    assert not ACTUAL.exists() and not ACTUAL.is_symlink()
    assert not HOST.exists() and not HOST.is_symlink()
    assert all(not (BASE / name).exists() for name in GENERATED)
    disk = os.statvfs(BASE)
    assert disk.f_bavail * disk.f_frsize >= 536870912, "SOURCE_BUILD_FREE_SPACE_512_MIB"
    science = BASE / "science"
    scientific = json.loads(read(BASE / "basis/SCIENTIFIC_PACKET_IDENTITIES_V1.json"))
    assert len(scientific["files"]) == 91
    for row in scientific["files"]:
        data = read(science / row["path"])
        assert pin(data) == {key: row[key] for key in ("bytes", "sha256")}
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == row["git_blob"]
    original_freeze_data = read(science / "SOURCE_FREEZE_V2.json")
    assert pin(original_freeze_data) == {"bytes": 36219,
        "sha256": "3643d8914405306692bfdc2c6fbfe1300376c64bf5ba86d420b2727d826f06d9"}
    original_freeze = json.loads(original_freeze_data)
    assert len(original_freeze["files"]) == 87
    assert original_freeze["generation"] == "7010126844cf2ab889c6f4ab713f8787067df21c277023d1758dadb1cad5ffd1"
    for row in original_freeze["files"]:
        assert pin(read(science / row["path"])) == {key: row[key] for key in ("bytes", "sha256")}
    contract_path = science / "science_repo/unsmoothed_head_bridge_qualification_v2/q_contract.py"
    contract_tree = ast.parse(read(contract_path), filename=str(contract_path))
    literal = lambda name: ast.literal_eval(assigned(contract_tree, name))
    row_ids, point_ids, batch_ids = literal("ROW_IDS"), literal("POINT_IDS"), literal("BATCH_IDS")
    ids = row_ids + point_ids + batch_ids
    references = row_ids[:8] + point_ids[:2]
    assert (len(row_ids), len(point_ids), len(batch_ids), len(set(ids))) == (24, 4, 4, 32)
    normal = set(literal("NORMAL_TOP"))
    normal |= {"cases/" + name + "/" + leaf for name in ids for leaf in literal("CASE_FILES")}
    normal |= {"reference/" + name + "/" + leaf for name in references for leaf in literal("REFERENCE_FILES")}
    allowed = normal | {"FAILURE.json"}
    allowed |= {"cases/" + name + "/OBSERVATION_FAILURE.json" for name in ids}
    allowed |= {"reference/" + name + "/OBSERVATION_FAILURE.json" for name in references}
    preseal = {"SOURCE_BEFORE.json", "RESOURCE_BEFORE.json", "FIXTURE_PLAN.json",
        "IMPORTS_CANDIDATE.json", "IMPORTS_SEALED.json", "LIBRARY_BEFORE.json", "LIBRARY_AFTER.json"}
    preseal |= {"cases/" + name + "/" + leaf for name in ids
                for leaf in ("INPUT.json", "ENTERED.json", "RETURNED.json", "WORK.json")}
    output = json.loads(read(science / "OUTPUT_LIMITS_V2.json"))
    assert output["normal_paths"] == sorted(normal) and len(normal) == 207
    assert output["allowed_paths"] == sorted(allowed) and len(allowed) == 250
    assert output["preseal_paths"] == sorted(preseal) and len(preseal) == 135
    assert (output["file_byte_cap"], output["total_byte_cap"], output["retained_file_count_cap"]) == (8388608, 67108864, 256)
    q_entry = science / "science_repo/unsmoothed_head_bridge_qualification_v2/q_entry.py"
    cli = [ast.literal_eval(node.args[0]) for node in ast.walk(ast.parse(read(q_entry)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == "add_argument" and node.args]
    assert cli == ["--bundle", "--freeze-sha256", "--output"]
    writer_pin = write("SCIENCE_WRITER_CONTRACT_V1.json", {
        "schema": "hepta.unsmoothed32.literal-writer-contract.v1",
        "row_ids": row_ids, "point_ids": point_ids, "batch_ids": batch_ids,
        "normal_paths": sorted(normal), "allowed_paths": sorted(allowed), "preseal_paths": sorted(preseal),
        "normal_count": 207, "allowed_count": 250, "preseal_count": 135,
        "scientific_file_cap": 8388608, "scientific_total_cap": 67108864,
        "scientific_count_cap": 256, "science_generation": original_freeze["generation"],
        "contract_source": {"path": str(contract_path.relative_to(BASE)), **pin(read(contract_path))},
        "output_contract": {"path": "science/OUTPUT_LIMITS_V2.json", **pin(read(science / "OUTPUT_LIMITS_V2.json"))},
        "method": "AST literal assignments and finite Cartesian name sets; no scientific import",
        "candidate_calls": 0, "fixture_calls": 0, "reference_calls": 0})
    route_tree = ast.parse(read(BASE / "transport/route_support.py"))
    constants = {}
    for node in route_tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                constants[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    limits_ast = assigned(route_tree, "LIMITS")
    limits = {ast.literal_eval(key): constants[value.id] if isinstance(value, ast.Name) else ast.literal_eval(value)
              for key, value in zip(limits_ast.keys, limits_ast.values)}
    assert limits["science_seconds"] == 240 and limits["supervisor_seconds"] == 270
    assert limits["capture_outer_seconds"] == 300 and limits["per_process_as_bytes"] == 536870912
    rows, ast_rows, entries = [], [], 0
    for path in sorted(BASE.rglob("*")):
        entries += 1
        assert entries <= 1024
        st = path.lstat()
        assert stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)
        if stat.S_ISDIR(st.st_mode):
            continue
        name = path.relative_to(BASE).as_posix()
        assert name.isascii() and len(name) <= 240
        data = read(path)
        rows.append({"path": name, **pin(data)})
        if name.endswith(".py"):
            tree = ast.parse(data, filename=name)
            ast_rows.append({"path": name, "nodes": sum(1 for _ in ast.walk(tree))})
    assert len(rows) <= 128 and sum(row["bytes"] for row in rows) <= 4000000
    freeze_pin = write("SOURCE_FREEZE_V1.json", {
        "schema": "hepta.unsmoothed32.transport-source-freeze.v1", "status": "SOURCE_ONLY",
        "files": rows, "files_count": len(rows), "bytes": sum(row["bytes"] for row in rows),
        "science_packet_blob": "a886fddf6a2ee33cd41e553737893ebdb295e6be",
        "source_review_blob": "025ebd7af94ef1fcc28acd416d349b627d3dbcc1"})
    environment = json.loads(read(BASE / "basis/POCKET4_ENVIRONMENT_BEFORE_V1.json"))
    assert environment["scientific_imports"] == environment["candidate_calls"] == environment["reference_calls"] == 0
    assert str(Path(sys.executable).resolve()) == environment["python_executable"]
    assert sys.version == environment["python_version"]
    run = {
        "schema": "hepta.unsmoothed32.pocket4-run.v1", "request_id": REQUEST,
        "source_root": str(science), "actual_root": str(ACTUAL), "launch_root": str(HOST),
        "source_freeze": freeze_pin, "science_freeze": pin(original_freeze_data),
        "science_generation": original_freeze["generation"], "writer_contract": writer_pin,
        "environment": environment, "limits": limits,
        "maximum_scientific_executions_all_routes": 1, "prior_scientific_executions": 0,
        "science_argv": [str(science / "RUN_QUALIFICATION.py"),
            "--bundle", str(science), "--freeze-sha256", pin(original_freeze_data)["sha256"],
            "--output", str(ACTUAL / "science")],
        "child_argv_prefix": [environment["python_executable"], "-B", "-I",
            str(BASE / "transport/science_child.py"), "--run", str(BASE / "RUN_V1.json"), "--run-sha256"],
        "delivery": {"archive_name": "UNSMOOTHED32_COMPLETE_ORIGINALS_V1.zip",
            "archive_max_bytes": 113246208, "archive_payload_max_bytes": 104857600,
            "archive_member_cap": 448, "host_stream_cap_each": 4194304,
            "source_static_cap_bytes": 4194304, "complete_archive_before_process_return": True,
            "git_byte_carrier_before_orchestration_return": True,
            "library_delivery_currently_available": False,
            "scientific_retry_after_delivery_failure": False, "whole_worker_cap_bytes": 218103808},
        "scientific_case_scope": {"candidate_calls": 32, "returns": 11, "expected_refusals": 21,
            "row_calls": 24, "point_calls": 4, "batch_calls": 4, "fixture_factories": 3,
            "preseal_originals": 135, "independent_reference_calls": 10,
            "exact_row_references": 8, "decimal_point_references": 2, "completed_rows": 76,
            "batch_rows_checked": 68, "ndu_backups": 1, "model_calls": 0, "training_calls": 0},
        "route_scope": "Configured pocket4 route after local executor outage; historic cloud observations do not mean permanent unavailability.",
        "execution_requires_separate_positive_root_authorization": True}
    run_pin = write("RUN_V1.json", run)
    invocation = {
        "schema": "hepta.unsmoothed32.pocket4-invocation.v1",
        "typed_args": {"host": "pocket4", "executable": environment["python_executable"],
            "args": ["-B", "-I", str(BASE / "transport/CAPTURE_ONCE.py"), "--run", str(BASE / "RUN_V1.json"),
                "--run-sha256", run_pin["sha256"], "--authorization", str(BASE / "EXECUTION_AUTHORIZATION_V1.json"),
                "--authorization-sha256", "ROOT_AUTHORIZATION_SHA256_REQUIRED"],
            "cwd": str(BASE), "env": {"PYTHONDONTWRITEBYTECODE": "1"},
            "cpu_quota_percent": 100, "memory_max_bytes": 1073741824,
            "nice": 10, "timeout_seconds": 300,
            "idempotency_key": "ndu-unsmoothed32-pocket4-actual-ca8ebade3ce1-v1"},
        "outer_seconds": 300, "maximum_invocations": 1,
        "post_terminal": "Retain durable remote ZIP and receipt, and save exact byte chunks plus carrier to immutable Git in the same orchestration; Library remains pending."}
    invocation_pin = write("H_INVOCATION_V1.json", invocation)
    receipt_pin = write("BUILD_RECEIPT_V1.json", {
        "schema": "hepta.unsmoothed32.metadata-build-receipt.v1", "passed": True,
        "source_freeze": freeze_pin, "run": run_pin, "invocation": invocation_pin,
        "writer_contract": writer_pin, "python_ast_only": ast_rows,
        "original_scientific_files_exact": 91, "source_freeze_originals_exact": 87,
        "normal_names": 207, "allowed_names": 250, "preseal_names": 135,
        "metadata_builds": 1, "candidate_imports": 0, "fixture_calls": 0, "reference_calls": 0,
        "actual_root_exists": ACTUAL.exists(), "launch_root_exists": HOST.exists()})
    print(json.dumps({"passed": True, "source_freeze": freeze_pin, "run": run_pin,
        "invocation": invocation_pin, "build_receipt": receipt_pin}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
