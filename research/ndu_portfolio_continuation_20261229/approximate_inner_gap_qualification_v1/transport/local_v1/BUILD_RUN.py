"""Metadata-only binding of the unchanged Gap22 source and one fresh local invocation."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import stat
import sys

BASE = Path(__file__).resolve().parent
EXPECTED_BASE = Path("/tmp/ndu-gap22-local-transport-ca8ebade3ce1-v1")
ACTUAL = Path("/tmp/ndu-gap22-local-actual-ca8ebade3ce1-v1")
HOST = Path("/tmp/ndu-gap22-local-launch-ca8ebade3ce1-v1")
REQUEST = "ndu-gap22-local-ca8ebade3ce1-v1"
SCIENCE_FREEZE_SHA256 = "11af101ec6f957a94d80c11f8e9ca8894e6cb5a670b73206bf41979df50548a2"
GENERATED = ("SOURCE_FREEZE_V1.json", "RUN_V1.json", "LOCAL_INVOCATION_V1.json",
             "BUILD_RECEIPT_V1.json", "basis/LOCAL_ENVIRONMENT_BEFORE_V1.json")
IDENTITY_MODULES = ("ast", "hashlib", "json", "pathlib", "stat", "os", "sys",
    "time", "resource", "signal", "math", "fractions", "decimal", "_decimal",
    "_hashlib", "_json", "struct", "_struct", "zipfile", "zlib", "ctypes",
    "_ctypes", "subprocess", "selectors", "select")


def raw_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2,
                       allow_nan=False) + "\n").encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bounded_read(path, limit=4194304):
    fd, chunks, size, first, first_tb = None, [], 0, None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError("METADATA_READ_BOUND")
        while True:
            chunk = os.read(fd, min(65536, limit + 1 - size))
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                raise ValueError("METADATA_READ_GROWTH")
            chunks.append(chunk)
    except BaseException as error:
        first, first_tb = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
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
    return b"".join(chunks)


def write(name, value):
    raw = raw_json(value)
    if len(raw) > 4194304:
        raise ValueError("METADATA_WRITE_BOUND")
    path, stream, first, first_tb = BASE / name, None, None, None
    try:
        stream = path.open("xb")
        if stream.write(raw) != len(raw):
            raise OSError("metadata short write")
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
    assert bounded_read(path) == raw
    return pin(raw)


def environment():
    assert sys.version_info >= (3, 11) and sys.platform.startswith("linux")
    assert 0 in os.sched_getaffinity(0), "CPU_ZERO_REQUIRED_BY_ROUTE"
    executable = Path(sys.executable).resolve(strict=True)
    paths, modules = {executable}, []
    for name in IDENTITY_MODULES:
        spec = importlib.util.find_spec(name)
        origin = None if spec is None else spec.origin
        modules.append({"module": name, "origin": origin})
        if origin not in (None, "built-in", "frozen"):
            paths.add(Path(origin).resolve(strict=True))
    files = [{"path": str(path), **pin(bounded_read(path, 67108864))}
             for path in sorted(paths)]
    assert len(files) <= 64 and sum(row["bytes"] for row in files) <= 134217728
    return {"python_executable": str(executable), "python_version": sys.version,
        "version_info": list(sys.version_info[:3]), "sys_platform": sys.platform,
        "platform": platform.platform(), "affinity_before": sorted(os.sched_getaffinity(0)),
        "identity_files": files, "selected_module_origins": modules,
        "scope": "Selected interpreter/stdlib identities, not all dynamic dependencies.",
        "scientific_imports": 0, "candidate_calls": 0, "reference_calls": 0}


def literal_limits(tree):
    definitions = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                try:
                    definitions[target.id] = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    pass
    values = [node.value for node in tree.body if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "LIMITS" for t in node.targets)]
    assert len(values) == 1 and isinstance(values[0], ast.Dict)
    return {ast.literal_eval(key):
            definitions[value.id] if isinstance(value, ast.Name) else ast.literal_eval(value)
            for key, value in zip(values[0].keys, values[0].values)}


def original_plan(plan, ledger):
    ids = ["P%02d" % i for i in range(1, 9)] + ["R%02d" % i for i in range(1, 15)]
    positives = ids[:8]
    normal = {"SOURCE_BEFORE.json", "CANDIDATE_SEAL.json", "REFERENCE_MODULE.json",
              "QUALIFICATION.json", "SOURCE_AFTER.json", "RESOURCE.json"}
    normal.update("cases/%s/%s.json" % (case, name) for case in ids
                  for name in ("INPUT", "WORK", "OUTCOME", "CHECK"))
    normal.update("cases/%s/%s.json" % (case, name) for case in positives
                  for name in ("REFERENCE", "REFERENCE_CHECK", "RETURNED"))
    normal.update("events/%03d.json" % i for i in range(62))
    allowed = normal | {"FAILURE.json", "SECONDARY.json"}
    allowed.update("cases/%s/RETURNED.json" % case for case in ids)
    preseal = {"SOURCE_BEFORE.json"}
    preseal.update("cases/%s/%s.json" % (case, name) for case in ids
                   for name in ("INPUT", "OUTCOME", "WORK"))
    preseal.update("cases/%s/RETURNED.json" % case for case in positives)
    preseal.update("events/%03d.json" % i for i in range(44))
    assert (len(normal), len(allowed), len(preseal)) == (180, 196, 119)
    assert plan["normal_paths"] == sorted(normal) and plan["allowed_paths"] == sorted(allowed)
    assert plan["preseal_paths"] == sorted(preseal) and plan["event_count"] == 62
    assert plan["file_count_cap"] == 256 and plan["total_byte_cap"] == 134217728
    assert ledger["case_order"] == ids and ledger["reference_ids"] == positives
    assert ledger["candidate_calls"] == 22 and ledger["reference_calls"] == 8
    assert ledger["reference_steps_total"] == 2340 and ledger["actual_calls"] is None


def main():
    assert BASE == EXPECTED_BASE and len(str(BASE / "science")) <= 240
    assert all(not path.is_symlink() for path in (BASE, *BASE.parents))
    assert not ACTUAL.exists() and not HOST.exists()
    assert not (BASE / "EXECUTION_AUTHORIZATION_V1.json").exists()
    assert all(not (BASE / name).exists() for name in GENERATED)
    stats = os.statvfs(BASE)
    assert stats.f_bavail * stats.f_frsize >= 536870912, "SOURCE_BUILD_FREE_SPACE_512_MIB"
    scientific = json.loads(bounded_read(BASE / "basis/SCIENTIFIC_PACKET_IDENTITIES_V1.json"))
    assert len(scientific["files"]) == 45 and len({r["path"] for r in scientific["files"]}) == 45
    for row in scientific["files"]:
        name = row["path"]
        assert name.isascii() and len(name) <= 240 and not name.startswith("/")
        assert all(part not in ("", ".", "..") for part in name.split("/"))
        assert pin(bounded_read(BASE / "science" / name)) == {
            "bytes": row["bytes"], "sha256": row["sha256"]}
    science_names = sorted(path.relative_to(BASE / "science").as_posix()
                           for path in (BASE / "science").rglob("*") if path.is_file())
    assert science_names == sorted(row["path"] for row in scientific["files"])
    science_freeze = pin(bounded_read(BASE / "science/SOURCE_FREEZE_V1.json"))
    assert science_freeze == {"bytes": 12776, "sha256": SCIENCE_FREEZE_SHA256}
    writer_raw = bounded_read(BASE / "science/OUTPUT_LIMITS_V1.json")
    ledger_raw = bounded_read(BASE / "science/CALL_LEDGER_V1.json")
    original_plan(json.loads(writer_raw), json.loads(ledger_raw))
    observed_environment = environment()
    environment_pin = write("basis/LOCAL_ENVIRONMENT_BEFORE_V1.json", observed_environment)
    limits = literal_limits(ast.parse(bounded_read(BASE / "transport/route_support.py")))
    rows, ast_rows, entries = [], [], 0
    for path in sorted(BASE.rglob("*")):
        entries += 1
        assert entries <= 512
        mode = path.lstat().st_mode
        assert stat.S_ISREG(mode) or stat.S_ISDIR(mode)
        if stat.S_ISDIR(mode):
            continue
        raw, name = bounded_read(path), path.relative_to(BASE).as_posix()
        assert name.isascii() and len(name) <= 240
        rows.append({"path": name, **pin(raw)})
        if name.endswith(".py"):
            parsed = ast.parse(raw, filename=name)
            ast_rows.append({"path": name, "nodes": sum(1 for _ in ast.walk(parsed))})
    assert len(rows) <= 87 and sum(row["bytes"] for row in rows) < 1800000
    freeze = write("SOURCE_FREEZE_V1.json", {
        "schema": "hepta.gap22.transport-source-freeze.v1", "status": "SOURCE_ONLY",
        "files": rows, "files_count": len(rows), "bytes": sum(r["bytes"] for r in rows),
        "science_packet_blob": "28892789db6e76fc87d64dcaecc3e12a669e202b",
        "source_review_blob": "12c05d64e8682a4f02b94154d3434038f5c8e38f"})
    run = {
        "schema": "hepta.gap22.local-run.v1", "request_id": REQUEST,
        "source_root": str(BASE / "science"), "actual_root": str(ACTUAL), "launch_root": str(HOST),
        "source_freeze": freeze, "science_freeze": science_freeze,
        "writer_contract": pin(writer_raw), "call_ledger": pin(ledger_raw),
        "environment": observed_environment, "limits": limits,
        "maximum_scientific_executions_all_routes": 1, "prior_scientific_executions": 0,
        "science_argv": [str(BASE / "science/RUN_QUALIFICATION.py"),
            "--source-root", str(BASE / "science"), "--output", str(ACTUAL / "science"),
            "--freeze-sha256", SCIENCE_FREEZE_SHA256],
        "child_argv_prefix": [observed_environment["python_executable"], "-B", "-I",
            str(BASE / "transport/science_child.py"), "--run", str(BASE / "RUN_V1.json"),
            "--run-sha256"],
        "delivery": {"archive_name": "GAP22_COMPLETE_ORIGINALS_V1.zip",
            "archive_max_bytes": 167772160, "archive_payload_max_bytes": 155189248,
            "archive_member_cap": 320, "host_stream_cap_each": 1048576,
            "source_static_cap_bytes": 2097152, "complete_archive_before_process_return": True,
            "library_upload_before_orchestration_yield": True,
            "library_identity_required_for_delivery_pass": True,
            "scientific_retry_after_delivery_failure": False, "whole_worker_cap_bytes": 335544320},
        "scientific_case_scope": {"candidate": 22, "positive": 8, "refusals": 14,
            "independent_references": 8, "preseal_files": 119, "events": 62,
            "primitive_attempts": 829, "primitive_completed": 824,
            "checkpoint_attempts": 1683, "checkpoint_completed": 1681,
            "reference_steps": 2340, "model_calls": 0, "training_calls": 0},
        "preferred_route_observation": "basis/ROUTE_SCOPE_V1.json",
        "execution_requires_separate_positive_root_authorization": True}
    run_pin = write("RUN_V1.json", run)
    invocation = {"schema": "hepta.gap22.local-invocation.v1",
        "executable": observed_environment["python_executable"],
        "args": ["-B", "-I", str(BASE / "transport/CAPTURE_ONCE.py"),
            "--run", str(BASE / "RUN_V1.json"), "--run-sha256", run_pin["sha256"],
            "--authorization", str(BASE / "EXECUTION_AUTHORIZATION_V1.json"),
            "--authorization-sha256", "ROOT_AUTHORIZATION_SHA256_REQUIRED"],
        "cwd": str(BASE), "outer_seconds": 240, "maximum_invocations": 1,
        "post_terminal": "Save archive and receipt to Library in the same orchestration invocation."}
    inv_pin = write("LOCAL_INVOCATION_V1.json", invocation)
    receipt = write("BUILD_RECEIPT_V1.json", {
        "schema": "hepta.gap22.metadata-build-receipt.v1", "passed": True,
        "source_freeze": freeze, "run": run_pin, "invocation": inv_pin,
        "environment": environment_pin, "writer_contract": pin(writer_raw),
        "call_ledger": pin(ledger_raw), "python_ast_only": ast_rows,
        "metadata_builds": 1, "candidate_imports": 0, "fixture_calls": 0,
        "reference_calls": 0, "actual_root_exists": ACTUAL.exists(), "launch_root_exists": HOST.exists()})
    print(json.dumps({"passed": True, "source_freeze": freeze, "run": run_pin,
          "invocation": inv_pin, "build_receipt": receipt}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
