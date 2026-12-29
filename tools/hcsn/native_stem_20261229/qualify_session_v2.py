"""Verify explicit migration, process restart and cleanup for the retained phase."""

import argparse
import ast
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.hcsn.native_stem_20261229 import session_v2
from tools.hcsn.native_stem_20261229 import state as retained_v1

CLOUD = ROOT / "research/cell_system_review_20261229/native_stem_cloud_integration"
ARCHIVE_SHA = "2af3ec8d0e9ec2cfd9126851b8fd23cb5e339d9521085090249b9de04323aa86"
SUBMITTED_SHA = "694ba6a01002e9dc45465a13800c1d71e8b71b1c64bfed10ffa6fb5fbe4f1844"
SCENARIOS = ("zero", "sweep", "switching", "random")


def checked(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("retained input identity differs")
    return raw


def mapped(path):
    return str(path) in Path("/proc/self/maps").read_text()


def source_manifest():
    result = {}
    for path in (Path(__file__).resolve(), Path(session_v2.__file__),
                 Path(retained_v1.__file__), Path(session_v2.native.__file__)):
        raw = path.read_bytes()
        result[str(path.relative_to(ROOT))] = {
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return result


def original_inputs():
    archive = checked((CLOUD / "rsi_native_phase_1596_v1.zip").read_bytes(), ARCHIVE_SHA)
    submitted = checked(gzip.decompress(
        (CLOUD / "submitted_source.recovered.py.gz").read_bytes()), SUBMITTED_SHA)
    module = ast.parse(submitted.decode())
    assignment = next(node for node in module.body if isinstance(node, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "PAYLOAD" for t in node.targets))
    payload = json.loads(zlib.decompress(base64.b64decode(ast.literal_eval(assignment.value))))
    decoded = {}
    for name, item in payload.items():
        raw = base64.b64decode(item["data"], validate=True)
        if len(raw) != item["bytes"]:
            raise ValueError("retained payload length differs")
        decoded[name] = checked(raw, item["sha256"])
    if len(decoded) != 23:
        raise ValueError("original payload file count differs")
    return zipfile.ZipFile(io.BytesIO(archive)), decoded


def worker(request, output):
    output.mkdir(parents=True, exist_ok=False)
    operation = request["operation"]
    before = time.perf_counter_ns()
    if operation == "legacy_resume":
        session = retained_v1.NativeSession.restore(
            request["checkpoint"], expected=request["expected"])
    elif operation == "migrate":
        session = session_v2.NativeSession.fork_retained_v1(
            request["checkpoint"], expected=request["expected"], branch_id=request["branch_id"])
    elif operation == "resume":
        session = session_v2.NativeSession.restore(
            request["checkpoint"], expected=request["expected"])
    else:
        raise ValueError("unknown operation")
    image = Path(session._phase._temporary.name) / "phase_step.so"
    if not mapped(image):
        raise ValueError("actual image mapping absent")
    try:
        initial = session.inspect()
        outputs = session.advance(
            request["controls"], expected_next_event_index=initial["next_event_index"])
        reference = session.checkpoint(
            output / "CHECKPOINT.json",
            expected_next_event_index=initial["next_event_index"] + len(outputs))
        calls = session.native_calls
        if calls != len(request["controls"]):
            raise ValueError("returned native count differs")
        trace = session_v2.encoded(outputs)
        session_v2.publish_new(output / "TRACE.json", trace)
    finally:
        session.close()
    remains = mapped(image)
    if operation != "legacy_resume" and remains:
        raise ValueError("managed image still mapped after close")
    receipt = {
        "schema": "hepta.hcsn.managed-phase-worker.v2", "operation": operation,
        "checkpoint": reference, "native_calls": calls, "full_output_words": 8,
        "trace_sha256": hashlib.sha256(trace).hexdigest(),
        "image_mapping_remains_after_close": remains,
        "legacy_mapping_lifetime_ends_with_this_process": operation == "legacy_resume",
        "snapshot_removed": not image.parent.exists(),
        "wall_ns": time.perf_counter_ns() - before,
        "driver_source_sha256": initial["kernel_binding"]["driver_source_sha256"],
        "worker_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "environment": {"python": sys.version, "system": platform.system(),
                        "machine": platform.machine(), "libc": list(platform.libc_ver())},
        "independent_native_refinement_proved": False,
        "production_owner_authority": False, "runtime_slot_changed": False,
    }
    session_v2.publish_new(output / "RECEIPT.json", session_v2.encoded(receipt))
    return receipt


def qualify(output):
    output.mkdir(parents=True, exist_ok=False)
    archive, decoded = original_inputs()
    plan = json.loads(decoded["TRANSFER_PLAN.json"])
    checked(Path(retained_v1.__file__).read_bytes(), session_v2.RETAINED_V1_DRIVER_SHA256)
    requests, runs, logs = (output / name for name in ("requests", "runs", "logs"))
    for directory in (requests, runs, logs, output / "inputs"):
        directory.mkdir()
    workers, rows = [], []
    start = time.perf_counter_ns()

    def execute(name, request):
        path = requests / (name + ".json")
        path.write_bytes(session_v2.encoded(request))
        destination = runs / name
        argv = [sys.executable, "-B", str(Path(__file__).resolve()),
                "--worker-request", str(path), "--output", str(destination)]
        before = time.perf_counter_ns()
        run = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=30,
                             env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        (logs / (name + ".stdout.log")).write_bytes(run.stdout)
        (logs / (name + ".stderr.log")).write_bytes(run.stderr)
        event = {"name": name, "exit_code": run.returncode, "argv": argv,
                 "observed_worker_wall_ns": time.perf_counter_ns() - before}
        workers.append(event)
        if run.returncode:
            (output / "FAILED_WORKER.json").write_bytes(session_v2.encoded(event))
            raise RuntimeError("qualification worker failed: " + name)
        receipt = json.loads((destination / "RECEIPT.json").read_bytes())
        event["native_calls"] = receipt["native_calls"]
        event["image_mapping_remains_after_close"] = receipt["image_mapping_remains_after_close"]
        return destination, receipt

    for name in SCENARIOS:
        cloud_raw = archive.read(f"transfers/runs/{name}_resume/CHECKPOINT.json")
        cloud_receipt = json.loads(archive.read(f"transfers/runs/{name}_resume/RECEIPT.json"))
        expected = cloud_receipt["checkpoint"]
        local_raw = decoded[f"expected/{name}_uninterrupted_checkpoint.json"]
        checked(cloud_raw, expected["checkpoint_sha256"])
        checked(local_raw, expected["checkpoint_sha256"])
        if cloud_raw != local_raw:
            raise ValueError("original cloud and local checkpoint bytes differ")
        paths = {}
        for origin, raw in (("cloud", cloud_raw), ("local", local_raw)):
            path = output / "inputs" / f"{name}_{origin}.json"
            path.write_bytes(raw)
            paths[origin] = path
        controls = plan["return_to_local_controls"][name]
        if len(controls) != 32:
            raise ValueError("original return control count differs")
        first, first_receipt = execute(name + "_cloud_migrate_16", {
            "operation": "migrate", "checkpoint": str(paths["cloud"]),
            "expected": expected, "branch_id": "managed-" + name, "controls": controls[:16],
        })
        second, second_receipt = execute(name + "_cloud_resume_16", {
            "operation": "resume", "checkpoint": str(first / "CHECKPOINT.json"),
            "expected": first_receipt["checkpoint"], "controls": controls[16:],
        })
        whole, _ = execute(name + "_local_migrate_32", {
            "operation": "migrate", "checkpoint": str(paths["local"]),
            "expected": expected, "branch_id": "managed-" + name, "controls": controls,
        })
        legacy, _ = execute(name + "_legacy_reference_32", {
            "operation": "legacy_resume", "checkpoint": str(paths["local"]),
            "expected": expected, "controls": controls,
        })
        cloud_trace = json.loads((first / "TRACE.json").read_bytes()) + json.loads(
            (second / "TRACE.json").read_bytes())
        local_trace = json.loads((whole / "TRACE.json").read_bytes())
        legacy_trace = json.loads((legacy / "TRACE.json").read_bytes())
        if cloud_trace != local_trace or local_trace != legacy_trace:
            raise ValueError("all eight integer output words did not agree")
        cloud_final, local_final = ((p / "CHECKPOINT.json").read_bytes() for p in (second, whole))
        if cloud_final != local_final:
            raise ValueError("new-driver final checkpoint bytes differ")
        state = json.loads(cloud_final)
        if (state["forked_from"] != expected
                or state["generation"] != expected["generation"] + 1
                or state["branch_id"] != "managed-" + name
                or state["kernel_binding"]["driver_source_sha256"] != session_v2.DRIVER_SHA256):
            raise ValueError("explicit migration lineage differs")
        if paths["cloud"].read_bytes() != cloud_raw or paths["local"].read_bytes() != local_raw:
            raise ValueError("original checkpoint was changed")
        rows.append({
            "scenario": name, "original_reference": expected,
            "all_eight_output_words_equal": True,
            "new_driver_final_checkpoint_bytes_equal": True,
            "independent_process_resume_after_steps": 16,
            "migration_generation_increment": 1,
            "original_checkpoint_unchanged": True,
            "final_checkpoint": second_receipt["checkpoint"],
            "returned_native_calls": {
                "cloud_migration_and_restart": 32, "local_migration": 32, "legacy_reference": 32},
        })
    summary = {
        "schema": "hepta.hcsn.managed-phase-migration-qualification.v2",
        "status": "passed", "new_execution": True,
        "historical_lost_return_files_recreated": False,
        "source_manifest": source_manifest(),
        "original_archive_sha256": ARCHIVE_SHA,
        "original_submitted_source_sha256": SUBMITTED_SHA,
        "original_payload_files_checked": len(decoded),
        "scenarios": rows, "workers": workers, "worker_processes": len(workers),
        "returned_native_calls": sum(row["native_calls"] for row in workers),
        "managed_returned_native_calls": sum(row["native_calls"] for row in workers
                                             if "legacy_reference" not in row["name"]),
        "legacy_reference_returned_native_calls": sum(row["native_calls"] for row in workers
                                                     if "legacy_reference" in row["name"]),
        "observed_qualification_wall_ns": time.perf_counter_ns() - start,
        "external_model_and_discovery_cost": None, "full_research_cost_complete": False,
        "original_kernel_wrapper_table_changed": False,
        "new_hia_proof_execution": False, "independent_native_refinement_proved": False,
        "production_owner_authority": False, "runtime_slot_changed": False,
        "rsi_improvement_established": False,
    }
    (output / "RESULT.json").write_bytes(session_v2.encoded(summary))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--worker-request", type=Path)
    args = parser.parse_args()
    if args.worker_request:
        result = worker(json.loads(args.worker_request.read_bytes()), args.output.resolve())
        print(json.dumps({"status": "passed", "native_calls": result["native_calls"]}))
    else:
        result = qualify(args.output.resolve())
        print(json.dumps({key: result[key] for key in (
            "status", "worker_processes", "returned_native_calls",
            "managed_returned_native_calls", "legacy_reference_returned_native_calls",
            "observed_qualification_wall_ns")}, sort_keys=True))
