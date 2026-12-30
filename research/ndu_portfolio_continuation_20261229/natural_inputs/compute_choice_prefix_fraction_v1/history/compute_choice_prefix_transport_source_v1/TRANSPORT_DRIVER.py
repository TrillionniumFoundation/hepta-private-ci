"""One independent OS driver for the unchanged 20-case pure-Fraction entry."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback


def expired(signum, frame):
    raise TimeoutError("frozen 90s transport-driver deadline")


def main():
    began = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--packet", required=True)
    parser.add_argument("--packet-sha256", required=True)
    parser.add_argument("--work", required=True)
    args = parser.parse_args()
    work = Path(args.work).resolve(strict=True)
    control = Path(__file__).resolve().parent
    sys.path.insert(0, str(control))
    from transport_io import pin, write_json, source_check, retain
    from baseline_setup_supervisor_v1 import supervise
    raw = Path(args.packet).read_bytes()
    if len(raw) > 4 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != args.packet_sha256:
        raise ValueError("exact bounded packet")
    packet = json.loads(raw)
    if packet["schema"] != "hepta.compute-prefix-public-packet.v1":
        raise ValueError("packet schema")
    run_raw = base64.b64decode(packet["run_b64"], validate=True)
    if hashlib.sha256(run_raw).hexdigest() != packet["run_sha256"]:
        raise ValueError("exact run freeze")
    run = json.loads(run_raw)
    if run["schema"] != "hepta.compute-prefix-public-run.v1":
        raise ValueError("run schema")
    if (run["scientific_deadline_seconds"], run["driver_deadline_seconds"],
            run["scientific_address_space_bytes"]) != (20, 90, 134217728):
        raise ValueError("frozen scientific and transport bounds")
    allowed = {row["relative_path"]: row for row in run["packet_files"]}
    if (len(allowed) != len(run["packet_files"]) or len(packet["files"]) != len(allowed)
            or set(allowed) != {row["relative_path"] for row in packet["files"]}):
        raise ValueError("packet exact file set")
    for item in packet["files"]:
        rel = Path(item["relative_path"])
        if rel.is_absolute() or ".." in rel.parts or rel.parts[0] not in {"source_root", "basis_repo", "basis_originals", "metadata"}:
            raise ValueError("bounded packet relative path")
        data = base64.b64decode(item["data_b64"], validate=True)
        expected = allowed[item["relative_path"]]
        if (len(data), hashlib.sha256(data).hexdigest()) != (expected["bytes"], expected["sha256"]):
            raise ValueError("packet member identity")
        path = work / rel
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    run_path = work / "RUN_FREEZE_V1.json"
    with run_path.open("xb") as stream:
        stream.write(run_raw)
    for item in run["executed_transport_files"]:
        found = pin(control / item["name"])
        if (found["bytes"], found["sha256"]) != (item["bytes"], item["sha256"]):
            raise ValueError("executed transport identity")
    cpus = sorted(os.sched_getaffinity(0))
    if not cpus:
        raise ValueError("available CPU affinity")
    os.sched_setaffinity(0, {cpus[0]})
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_FSIZE, (33554432, 33554432))
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 90 - (time.monotonic() - began)))
    os.environ["PYTHONNOUSERSITE"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    environment = {"python_version": sys.version, "python_executable": sys.executable,
        "driver_pid": os.getpid(), "affinity": sorted(os.sched_getaffinity(0)),
        "driver_address_space_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
        "driver_work_file_bytes": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "scientific_file_limit_set_by_transport_child_bytes": 2097152,
        "aggregate_memory_enforcement_claim": False,
        "provider_memory_enforcement": "not established by this AS-only contract"}
    if len(environment["affinity"]) != 1 or environment["driver_address_space_bytes"] != [134217728] * 2:
        raise ValueError("driver resource readback")
    write_json(work / "ENVIRONMENT.json", environment)
    before = source_check(work, run["packet_files"])
    write_json(work / "SOURCE_BEFORE.json", before)
    command = [sys.executable, "-I", "-S", "-B", str(control / "SCIENCE_CHILD.py"),
        "--work", str(work), "--freeze-sha256", run["execution_freeze"]["sha256"]]
    supervision_config = {"schema": "hepta.completion-supervisor-command.v1",
        "argv": command, "deadline_seconds": 20,
        "stdout": str(work / "science.stdout.log"),
        "stderr": str(work / "science.stderr.log")}
    write_json(work / "SUPERVISION_COMMAND.json", supervision_config)
    receipt = {"schema": "hepta.compute-prefix-transport-receipt.v1",
        "command": command, "run_freeze": pin(run_path),
        "packet": pin(Path(args.packet)),
        "scientific_launch_attempted": False, "scientific_process_created": None,
        "scientific_passed": False, "source_unchanged": False,
        "complete_tree_quiescent": False, "artifact_collection_complete": False,
        "provider_aggregate_memory_claim": False, "environment": environment}
    primary = None
    supervision = None
    try:
        receipt["scientific_launch_attempted"] = True
        supervision = supervise(supervision_config)
        receipt["scientific_process_created"] = supervision.get("scientific_leader_pid") is not None
        receipt["complete_tree_quiescent"] = supervision.get("complete_tree_quiescent") is True
        receipt["scientific_exit_code"] = supervision.get("scientific_exit_code")
        write_json(work / "SUPERVISION_RECEIPT.json", supervision)
        if not receipt["complete_tree_quiescent"]:
            raise RuntimeError("kernel ECHILD was not established; artifact access forbidden")
        after = source_check(work, run["packet_files"])
        write_json(work / "SOURCE_AFTER.json", after)
        receipt["source_unchanged"] = before == after
        qualification = work / "results" / "QUALIFICATION.json"
        child_receipt = work / "CHILD_RECEIPT.json"
        if qualification.exists() and child_receipt.exists():
            q = json.loads(qualification.read_bytes())
            child = json.loads(child_receipt.read_bytes())
            records = q.get("records", [])
            receipt["scientific_gates"] = {
                "supervision": supervision.get("passed") is True,
                "unique_process_exit_zero": supervision.get("scientific_exit_code") == 0,
                "qualification": q.get("passed") is True
                    and q.get("schema") == "hepta.copy-compute-prefix-qualification.v1",
                "case_count": q.get("expected_records") == 20 and len(records) == 20,
                "eight_positive": sum(r.get("kind") == "positive" for r in records) == 8,
                "twelve_rejections": q.get("expected_rejections") == 12
                    and sum(r.get("kind") == "rejection" for r in records) == 12,
                "all_records_passed": all(r.get("passed") is True for r in records),
                "no_models_native_roots": q.get("model_calls") == q.get("native_calls")
                    == q.get("numeric_roots") == 0 and child.get("torch_modules_loaded") is False,
                "no_owner_authority": q.get("authority") == "DENY_ALL"
                    and q.get("actual_owner_route_qualified") is False,
                "child_returned": child.get("entry_returned") is True,
                "source_unchanged": (q.get("sources_before") == q.get("sources_after")
                    == run["science_active_files"] and before == after),
                "all_basis_bytes_checked_by_entry": len(run["basis_files"]) == 141,
                "no_retention_errors": q.get("retention_errors") == [],
                "affinity": len(q.get("resources", {}).get("affinity", [])) == 1
                    and len(child.get("affinity", [])) == 1,
                "AS128MiB": q.get("resources", {}).get("rlimit_as") == [134217728] * 2
                    and child.get("rlimit_as") == [134217728] * 2,
                "FSIZE2MiB": child.get("rlimit_fsize") == [2097152] * 2}
            receipt["scientific_passed"] = all(receipt["scientific_gates"].values())
            receipt["qualification"] = pin(qualification)
            receipt["child_receipt"] = pin(child_receipt)
            receipt["case_count"] = len(records)
            receipt["rejection_count"] = sum(r.get("kind") == "rejection" for r in records)
            receipt["qualification_seconds"] = q.get("wall_seconds")
        else:
            receipt["scientific_terminal_missing"] = True
    except BaseException as error:
        primary = error
        receipt["primary_error"] = {"type": type(error).__name__, "message": str(error)[:2048],
                                   "traceback": traceback.format_exc()}
    receipt["driver_before_archival_seconds"] = time.monotonic() - began
    write_json(work / "RUN_RECEIPT.json", receipt)
    if receipt["complete_tree_quiescent"] is not True:
        if primary is not None:
            raise primary
        raise RuntimeError("no artifact access without ECHILD")
    rows = [(work / row["relative_path"], row["relative_path"]) for row in run["packet_files"]]
    rows += [(control / row["name"], "transport/" + row["name"]) for row in run["executed_transport_files"]]
    for name in ("RUN_FREEZE_V1.json", "ENVIRONMENT.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
                 "SUPERVISION_COMMAND.json", "SUPERVISION_RECEIPT.json", "CHILD_RECEIPT.json", "RUN_RECEIPT.json"):
        if (work / name).is_file():
            rows.append((work / name, "transport/" + name))
    rows.append((control / "PACKET.json", "transport/PACKET.json"))
    rows += [(work / name, "logs/" + name) for name in ("science.stdout.log", "science.stderr.log")]
    try:
        manifest, identity = retain(work, receipt, rows)
    except BaseException as error:
        write_json(work / "ARCHIVE_FAILED.json", {"type": type(error).__name__,
            "message": str(error)[:2048], "traceback": traceback.format_exc(),
            "scientific_primary_error": receipt.get("primary_error"),
            "originals_and_partial_archives_preserved": True})
        raise
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"passed": manifest["passed"], "scientific_passed": receipt["scientific_passed"],
        "complete_tree_quiescent": True, "delivery_manifest": identity,
        "returned_user_artifacts_including_manifest_bytes": manifest["returned_user_artifacts_including_manifest_bytes"],
        "worker_tree_bytes": manifest["worker_tree_bytes_including_originals_archives_and_manifest"],
        "driver_seconds": time.monotonic() - began}, sort_keys=True), flush=True)
    return 0 if manifest["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
