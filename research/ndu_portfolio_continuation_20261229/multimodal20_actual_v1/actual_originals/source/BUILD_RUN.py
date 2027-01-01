"""Metadata only: exact90 originals, AST literal lists and fresh concrete run."""
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

BASE = Path(__file__).resolve().parent
ACTUAL = Path("/home/alex/.local/share/ndu-multimodal20-pocket4-actual-ca8ebade3ce1-v1")
HOST = Path("/home/alex/.local/share/ndu-multimodal20-pocket4-launch-ca8ebade3ce1-v1")
REQUEST = "ndu-multimodal20-pocket4-ca8ebade3ce1-v1"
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
    assert len(scientific["files"]) == 90
    for row in scientific["files"]:
        data = read(science / row["path"])
        assert pin(data) == {key: row[key] for key in ("bytes", "sha256")}
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == row["git_blob"]
    original_freeze_data = read(science / "SOURCE_FREEZE_V1.json")
    assert pin(original_freeze_data) == {"bytes": 22940,
        "sha256": "826e640782055ca9549aa944c827376eda6afb44e7dc384516c9516c4529eb93"}
    original_freeze = json.loads(original_freeze_data)
    assert len(original_freeze["files"]) == 86
    for row in original_freeze["files"]:
        assert pin(read(science / row["path"])) == {key: row[key] for key in ("bytes", "sha256")}
    contract_path = science / "science_repo/fixed_law_multimodal_qualification_v1/q_contract.py"
    tree = ast.parse(read(contract_path), filename=str(contract_path))
    ids = ast.literal_eval(assigned(tree, "CASE_IDS"))
    errors = ast.literal_eval(assigned(tree, "ERRORS"))
    count_node = assigned(tree, "POINT_COUNTS")
    assert isinstance(count_node, ast.Call) and isinstance(count_node.func, ast.Name)
    assert count_node.func.id == "dict" and len(count_node.args) == 1
    zip_node = count_node.args[0]
    assert isinstance(zip_node, ast.Call) and isinstance(zip_node.func, ast.Name)
    assert zip_node.func.id == "zip" and len(zip_node.args) == 2
    assert ast.dump(zip_node.args[0]) == ast.dump(ast.parse("CASE_IDS[:10]", mode="eval").body)
    point_values = ast.literal_eval(zip_node.args[1])
    assert point_values == (1, 1, 1, 1, 1, 1, 1, 1, 3, 0)
    counts = dict(zip(ids[:10], point_values))
    top_node = assigned(tree, "TOP_FILES")
    assert isinstance(top_node, ast.Call) and isinstance(top_node.func, ast.Name)
    assert top_node.func.id == "frozenset" and len(top_node.args) == 1
    top = set(ast.literal_eval(top_node.args[0]))
    assert len(ids) == len(set(ids)) == 20 and len(errors) == 10
    cases = {"cases/" + name + "/" + leaf for name in ids
             for leaf in ("INPUT.json", "ENTERED.json", "RETURNED.json", "CHECK.json")}
    refs = {"reference/" + name + "/point_%02d_%s.json" % (i, stage)
            for name in ids[:10] for i in range(counts[name])
            for stage in ("ENTERED", "RETURNED", "CHECK")}
    allowed, normal = top | cases | refs, (top - {"FAILURE.json"}) | cases | refs
    preseal = cases | {"SOURCE_BEFORE.json", "RESOURCE_BEFORE.json",
                       "FIXTURES.json", "IMPORTS_CANDIDATE.json"}
    output = json.loads(read(science / "OUTPUT_LIMITS_V1.json"))
    assert output["allowed_relative_paths"] == sorted(allowed) and len(allowed) == 127
    assert len(normal) == 126 and len(preseal) == 84
    assert output["caps"] == {"json_writer_bytes": 2097152, "fsize_bytes": 4194304,
        "total_bytes": 8388608, "file_count": 192, "address_space_bytes": 536870912,
        "affinity_cpus": 1}
    q_entry = science / "science_repo/fixed_law_multimodal_qualification_v1/q_entry.py"
    cli = [ast.literal_eval(node.args[0]) for node in ast.walk(ast.parse(read(q_entry)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == "add_argument" and node.args]
    assert cli == ["--bundle", "--output"]
    writer_pin = write("SCIENCE_WRITER_CONTRACT_V1.json", {
        "schema": "hepta.multimodal20.literal-writer-contract.v1",
        "case_ids": ids, "errors": errors, "point_counts": counts,
        "normal_paths": sorted(normal), "allowed_paths": sorted(allowed), "preseal_paths": sorted(preseal),
        "normal_count": 126, "allowed_count": 127, "preseal_count": 84,
        "scientific_json_cap": 2097152, "scientific_file_cap": 4194304,
        "scientific_total_cap": 8388608, "scientific_count_cap": 192,
        "contract_source": {"path": str(contract_path.relative_to(BASE)), **pin(read(contract_path))},
        "output_contract": {"path": "science/OUTPUT_LIMITS_V1.json", **pin(read(science / "OUTPUT_LIMITS_V1.json"))},
        "method": "AST literal assignments and fixed Cartesian names; no scientific import",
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
        "schema": "hepta.multimodal20.transport-source-freeze.v1", "status": "SOURCE_ONLY",
        "files": rows, "files_count": len(rows), "bytes": sum(row["bytes"] for row in rows),
        "science_packet_blob": "0e139e2bc3790e5739584ac2994b5218571f27eb",
        "source_review_blob": "3e20803eed1be03c568350e92b6fb12ee5f27136"})
    environment = json.loads(read(BASE / "basis/POCKET4_ENVIRONMENT_BEFORE_V1.json"))
    assert environment["scientific_imports"] == environment["candidate_calls"] == environment["reference_calls"] == 0
    assert str(Path(sys.executable).resolve()) == environment["python_executable"]
    assert sys.version == environment["python_version"]
    run = {
        "schema": "hepta.multimodal20.pocket4-run.v1", "request_id": REQUEST,
        "source_root": str(science), "actual_root": str(ACTUAL), "launch_root": str(HOST),
        "source_freeze": freeze_pin, "science_freeze": pin(original_freeze_data),
        "writer_contract": writer_pin,
        "environment": environment, "limits": limits,
        "maximum_scientific_executions_all_routes": 1, "prior_scientific_executions": 0,
        "science_argv": [str(science / "RUN_QUALIFICATION.py"),
            "--bundle", str(science),
            "--output", str(ACTUAL / "science")],
        "child_argv_prefix": [environment["python_executable"], "-B", "-I",
            str(BASE / "transport/science_child.py"), "--run", str(BASE / "RUN_V1.json"), "--run-sha256"],
        "delivery": {"archive_name": "MULTIMODAL20_COMPLETE_ORIGINALS_V1.zip",
            "archive_max_bytes": 50331648, "archive_payload_max_bytes": 41943040,
            "archive_member_cap": 384, "host_stream_cap_each": 4194304,
            "source_static_cap_bytes": 4194304, "complete_archive_before_process_return": True,
            "git_byte_carrier_before_orchestration_return": True,
            "library_delivery_currently_available": False,
            "scientific_retry_after_delivery_failure": False, "whole_worker_cap_bytes": 100663296},
        "scientific_case_scope": {"candidate_calls": 20, "returns": 10, "expected_refusals": 10,
            "evaluate_at_calls": 17, "optimize_calls": 3, "fixture_factories": 1,
            "preseal_originals": 84, "independent_reference_calls": 11,
            "candidate_points": 11, "ndu_backups": 5, "reference_roots": 5,
            "reference_node_values": 18, "reference_node_gradient_coordinates": 35,
            "analytic_relations": 34, "model_calls": 0, "training_calls": 0},
        "route_scope": "Configured pocket4 route after local executor outage; historic cloud observations do not mean permanent unavailability.",
        "execution_requires_separate_positive_root_authorization": True}
    run_pin = write("RUN_V1.json", run)
    invocation = {
        "schema": "hepta.multimodal20.pocket4-invocation.v1",
        "typed_args": {"host": "pocket4", "executable": environment["python_executable"],
            "args": ["-B", "-I", str(BASE / "transport/CAPTURE_ONCE.py"), "--run", str(BASE / "RUN_V1.json"),
                "--run-sha256", run_pin["sha256"], "--authorization", str(BASE / "EXECUTION_AUTHORIZATION_V1.json"),
                "--authorization-sha256", "ROOT_AUTHORIZATION_SHA256_REQUIRED"],
            "cwd": str(BASE), "env": {"PYTHONDONTWRITEBYTECODE": "1"},
            "cpu_quota_percent": 100, "memory_max_bytes": 1073741824,
            "nice": 10, "timeout_seconds": 300,
            "idempotency_key": "ndu-multimodal20-pocket4-actual-ca8ebade3ce1-v1"},
        "outer_seconds": 300, "maximum_invocations": 1,
        "post_terminal": "Retain durable remote ZIP and receipt, and save exact byte chunks plus carrier to immutable Git in the same orchestration; Library remains pending."}
    invocation_pin = write("H_INVOCATION_V1.json", invocation)
    receipt_pin = write("BUILD_RECEIPT_V1.json", {
        "schema": "hepta.multimodal20.metadata-build-receipt.v1", "passed": True,
        "source_freeze": freeze_pin, "run": run_pin, "invocation": invocation_pin,
        "writer_contract": writer_pin, "python_ast_only": ast_rows,
        "original_scientific_files_exact": 90, "source_freeze_originals_exact": 86,
        "normal_names": 126, "allowed_names": 127, "preseal_names": 84,
        "metadata_builds": 1, "candidate_imports": 0, "fixture_calls": 0, "reference_calls": 0,
        "actual_root_exists": ACTUAL.exists(), "launch_root_exists": HOST.exists()})
    print(json.dumps({"passed": True, "source_freeze": freeze_pin, "run": run_pin,
        "invocation": invocation_pin, "build_receipt": receipt_pin}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
