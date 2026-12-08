"""Admit original per-task exports; a missing scientific part never qualifies.

Pure stdlib, no Torch, no scientific dispatch, no parameter/source changes.
The provider packet contains byte-exact original REQUEST/START/STATUS/LOG files.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


ROOT = Path("/home/qq/HeptaRuntimeTasks/ndu-recursive-harmonic-two-step-20261208-88bf4ebef313")
PROTOCOL_SHA = "ed1d7397af34013ffeca208f7d15ae418f358d6f9fabb4018e66c3b6f783a4e0"
RUNNER_SHA = "5609d10609533708949618649997de6fc30ae5bc47cee86ed12c9eb136837357"
ENVELOPE_SHA = "052631aa5cad0d791755181fcdef7b56e6b07a87f6f5c1da5bba86c991a79459"
PLAN_SHA = "c26b63c628446e2cc8123556f4077cf9eb0f77ed0b4c6ebe7dd2d130d0d30d3a"
NATIVE_FILES = ("REQUEST.json", "START.json", "STATUS.json", "LOG.json")
ENVELOPE_FILES = ("CLAIM.json", "DISPATCH.json", "SCIENCE_EXIT.json", "SCIENCE_STDOUT.txt", "SCIENCE_STDERR.txt", "VERIFIED.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def publish_exact(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.is_file() and not path.is_symlink() and path.read_bytes() == raw,
                "Existing retained original differs; never overwrite")
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def unwrap(value):
    require(not value.get("isError", False), "Failed original provider observation")
    return value.get("structuredContent") or json.loads(next(row["text"] for row in value["content"] if row["type"] == "text"))


def admitted_provider(row, plan, limits):
    require(set(row["files"]) == set(NATIVE_FILES), "Original provider receipt set incomplete")
    decoded, paths = {}, []
    for name in NATIVE_FILES:
        record = row["files"][name]
        raw = record["text"].encode()
        require(len(raw) == record["bytes"] and hashlib.sha256(raw).hexdigest() == record["sha256"],
                "Original provider receipt bytes differ")
        destination = ROOT / "provider_receipts" / row["label"] / name
        publish_exact(destination, raw)
        decoded[name] = json.loads(raw)
        paths.append(destination)
    request = decoded["REQUEST.json"]
    started, status, log = (unwrap(decoded[name]) for name in NATIVE_FILES[1:])
    job = started["job"]
    require(request["host"] == "ai395" and request["executable"] == plan["python"]
            and request["cwd"] == str(ROOT) and request["idempotency_key"] == row["execution_key"]
            and job["idempotency_key"] == row["execution_key"] and job["host"] == "ai395"
            and job["args"] == request["args"] and job["executable"] == request["executable"]
            and job["cwd"] == request["cwd"] and status["job_id"] == log["job_id"] == job["id"],
            "Original provider identity or request changed")
    for name in ("nice", "cpu_quota_percent", "memory_max_bytes"):
        require(request[name] == limits[name], "Original native job resource request differs")
    require(request["timeout_seconds"] == limits["job_wall_seconds"], "Original host wall cap differs")
    if "stdin" in request:
        require(hashlib.sha256(request["stdin"].encode()).hexdigest() == ENVELOPE_SHA,
                "Original inline operational wrapper differs")
    else:
        wrapper_path = ROOT / "recursive_ai395_task_envelope_v1.py"
        require(sha(wrapper_path) == ENVELOPE_SHA and str(wrapper_path) in request["args"],
                "Preuploaded operational wrapper identity differs")
        require(ENVELOPE_SHA in request["args"][2], "Short-argv bootstrap does not attest exact wrapper bytes")
    require(status["state"] == "succeeded" and status["exit_code"] == 0 and not status["timed_out"]
            and not status["cancelled"] and status["output_complete"] and status["output_durable"]
            and status["terminal_publication_confirmed"], "Original job is not a durable complete success")
    for name in ("stdout", "stderr"):
        stream = log[name]
        raw = bytes.fromhex(stream["bytes_hex"])
        require(stream["offset"] == 0 and stream["eof"] and stream["next_offset"] == stream["size"] == len(raw)
                and raw.decode() == stream["text"] and not status["log_truncated"][name]
                and status["log_bytes"][name]["seen"] == status["log_bytes"][name]["stored"] == len(raw),
                "Original job logs are incomplete")
    summary = json.loads(log["stdout"]["text"].splitlines()[-1])
    require(summary["status"] == "retained_pending_external_export_admission" and summary["label"] == row["label"],
            "Original success does not attest complete scientific retention")
    return paths, job, summary


def admit_part(row, plan, protocol, runner, packet_size):
    label = row["label"]
    expected = next(item for item in plan["tasks"] if item["label"] == label)
    require(expected["execution_key"] == row["execution_key"], "Changed original planned scientific key")
    limits = protocol["resource_limits"]
    provider_paths, job, summary = admitted_provider(row, plan, limits)
    tree, envelope = ROOT / "tasks" / label, ROOT / "envelopes" / label
    require({p.name for p in envelope.iterdir()} == set(ENVELOPE_FILES), "Failed or incomplete operational envelope")
    receipt_path = envelope / "VERIFIED.json"
    require(sha(receipt_path) == summary["envelope_sha256"], "Original operational envelope bytes differ")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["status"] == "retained_pending_external_export_admission"
            and receipt["execution_key"] == row["execution_key"] and receipt["resource_limits"] == limits
            and receipt["protocol_sha256"] == PROTOCOL_SHA and receipt["task_sha256"] == summary["task_sha256"],
            "Wrong operational retention identity")
    task = runner.verify_task(tree, summary["task_sha256"], protocol, PROTOCOL_SHA, "ai395")
    require(task["execution_key"] == row["execution_key"] and task["counts"] == receipt["counts"] == summary["counts"],
            "Scientific task and operational population differ")
    observed = receipt["observed_resources"]
    require(observed["cgroup_path"].endswith("/" + job["unit"] + ".service")
            and 0 < observed["cpu_quota"] * 100 <= observed["cpu_period"] * limits["cpu_quota_percent"]
            and 0 < observed["memory_max_bytes"] <= limits["memory_max_bytes"]
            and observed["nice"] >= limits["nice"] and receipt["science_wall_seconds"] <= limits["science_wall_seconds"]
            and receipt["envelope_wall_seconds_before_final_receipt"] < limits["job_wall_seconds"],
            "Actual original resource observation violates the preregistration")
    dispatch = json.loads((envelope / "DISPATCH.json").read_bytes())
    exited = json.loads((envelope / "SCIENCE_EXIT.json").read_bytes())
    require(dispatch["observed_resources"] == observed and dispatch["resource_limits"] == limits
            and dispatch["free_disk_before_dispatch"] >= limits["dispatch_disk_free_min_bytes"]
            and exited["returncode"] == 0 and not exited["timed_out"]
            and 0 < exited["allowed_wait_seconds"] <= limits["science_wall_seconds"]
            and exited["wall_seconds"] == receipt["science_wall_seconds"], "Original scientific wall/resource evidence differs")
    for name in ("STDOUT", "STDERR"):
        require(sha(envelope / ("SCIENCE_" + name + ".txt")) == exited[name.lower() + "_sha256"],
                "Original scientific child log differs")
    archive = ROOT / "retention" / (label + ".tar.gz")
    require(str(archive) == receipt["archive"] and sha(archive) == summary["archive_sha256"] == receipt["archive_sha256"]
            and archive.stat().st_size == summary["archive_bytes"] == receipt["archive_bytes"], "Full original archive differs")
    scientific_small = [tree / name for name in ("TASK.json", "ALL_FILES.json", "ENVIRONMENT.json")]
    scientific_small.append(tree / ("COMPONENTS/RESULT.json" if label == "components" else "RECURSIVE/RESULT.json"))
    if label != "components":
        scientific_small.append(tree / "ANCESTOR_IMPORT.json")
    payload = [archive, *[envelope / name for name in ENVELOPE_FILES], *provider_paths, *scientific_small]
    files = {str(path.relative_to(ROOT)): {"bytes": path.stat().st_size, "sha256": sha(path)} for path in payload}
    payload_bytes = sum(item["bytes"] for item in files.values())
    raw_bytes = sum(path.stat().st_size for path in tree.rglob("*") if path.is_file())
    envelope_bytes = sum(path.stat().st_size for path in envelope.iterdir())
    provider_bytes = sum(path.stat().st_size for path in provider_paths)
    manifest = {"schema": "hepta.recursive-ai395.actual-complete-part-export.v1", "status": "admitted_original_part",
                "label": label, "original_execution_key": row["execution_key"], "original_job_id": job["id"],
                "protocol_sha256": PROTOCOL_SHA, "task_sha256": summary["task_sha256"], "envelope_sha256": summary["envelope_sha256"],
                "source_manifest_sha256": protocol["source_manifest_sha256"], "counts": task["counts"], "files": files,
                "actual_payload_bytes": payload_bytes, "actual_export_parts_including_this_manifest": len(files) + 1,
                "this_manifest_bytes": 0, "actual_export_bytes_including_this_manifest": 0,
                "raw_scientific_bytes": raw_bytes, "original_archive_bytes": archive.stat().st_size,
                "original_envelope_bytes": envelope_bytes, "original_provider_receipt_copy_bytes": provider_bytes,
                "conservative_shared_packet_copy_charge_bytes": packet_size,
                "local_retained_bytes_including_conservative_packet_charge_and_manifest": 0,
                "read_only_shared_source_and_ancestor_inputs_charged_as_per_task_copies": False,
                "metadata_reserve_used_as_actual_measurement": False, "all_original_tree_bytes_verified": True,
                "full_cohort_qualified_by_this_part": False, "collector_torch_imports": 0, "extra_scientific_calls": 0}
    for _ in range(12):
        measured = len(encode(manifest))
        manifest["this_manifest_bytes"] = measured
        manifest["actual_export_bytes_including_this_manifest"] = payload_bytes + measured
        manifest["local_retained_bytes_including_conservative_packet_charge_and_manifest"] = \
            raw_bytes + envelope_bytes + provider_bytes + archive.stat().st_size + packet_size + measured
        if len(encode(manifest)) == measured:
            break
    else:
        raise ValueError("Manifest byte-count fixed point did not settle")
    require(manifest["actual_export_parts_including_this_manifest"] <= limits["export_parts_max"]
            and manifest["actual_export_bytes_including_this_manifest"] <= limits["compressed_export_max_bytes"]
            and manifest["local_retained_bytes_including_conservative_packet_charge_and_manifest"] <= limits["local_raw_archives_copies_max_bytes"],
            "Actual complete export or copies exceed preregistered total; preserve originals and do not qualify")
    path = ROOT / "retention" / (label + "_EXPORT_MANIFEST.json")
    publish_exact(path, encode(manifest))
    return {"label": label, "task_sha256": summary["task_sha256"], "export_manifest": str(path),
            "export_manifest_sha256": sha(path), "actual_export_bytes": manifest["actual_export_bytes_including_this_manifest"],
            "actual_export_parts": manifest["actual_export_parts_including_this_manifest"], "counts": task["counts"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-packet", required=True)
    parser.add_argument("--packet-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    require(sys.flags.dont_write_bytecode, "Immutable source must run with -B")
    packet_path = Path(args.provider_packet)
    require(sha(packet_path) == args.packet_sha256, "Original provider packet identity differs")
    packet = json.loads(packet_path.read_bytes())
    study = ROOT / "recursive-harmonic-two-step-v1"
    runner_path = study / "source/run_recursive_qualification_v1.py"
    require(sha(runner_path) == RUNNER_SHA and sha(study / "EXECUTION_PLAN.json") == PLAN_SHA, "Immutable runner/plan differs")
    spec = importlib.util.spec_from_file_location("sealed_recursive_runner", runner_path)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    protocol = runner.read_protocol(study / "RECURSIVE_PROTOCOL_V1.json", PROTOCOL_SHA)
    runner.verify_source(study / "source/RECURSIVE_SOURCE_MANIFEST_V1.json", protocol)
    plan = json.loads((study / "EXECUTION_PLAN.json").read_bytes())
    labels = [row["label"] for row in packet["parts"]]
    require(len(labels) == len(set(labels)) and set(labels) <= {row["label"] for row in plan["tasks"]}, "Unknown/repeated original part")
    rows = [admit_part(row, plan, protocol, runner, packet_path.stat().st_size) for row in packet["parts"]]
    missing = [row["label"] for row in plan["tasks"] if row["label"] not in labels]
    require("torch" not in sys.modules, "Pure-file admission imported Torch")
    result = {"schema": "hepta.recursive-ai395.actual-export-admission.v1", "status": "all_listed_original_exports_admitted",
              "protocol_sha256": PROTOCOL_SHA, "source_manifest_sha256": protocol["source_manifest_sha256"],
              "provider_packet_sha256": args.packet_sha256, "parts": rows, "missing_parts": missing,
              "overall_five_part_qualification": False, "sealed_full_cohort_collector_called": False,
              "unknown_effects_counted_as_zero": False, "torch_imports": 0, "extra_scientific_calls": 0,
              "optimizer_updates": 0, "all_originals_retained_unchanged": True}
    publish_exact(Path(args.output), encode(result))
    print(json.dumps({"status": result["status"], "admitted_parts": len(rows), "missing_parts": missing,
                      "overall_five_part_qualification": False, "receipt_sha256": sha(args.output)}))


if __name__ == "__main__":
    main()
