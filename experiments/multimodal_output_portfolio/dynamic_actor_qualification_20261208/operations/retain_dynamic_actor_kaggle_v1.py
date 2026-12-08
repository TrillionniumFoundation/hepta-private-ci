"""Retain a new original dynamic actor task; no provider or neural operation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import tarfile
import traceback

import dynamic_actor_retention_common_v1 as common


SCHEMA = "hepta.dynamic-actor.original-kaggle-retention.v1"
COMMON_SHA = "f00e734bf5c0dfb161fb757525a07844da98d2c74549c67b8c0aeaf5648cfe80"


def reconstruct(artifacts, destination, manifest, stored_bytes, t):
    t.require(manifest["schema"] == "hepta.dynamic-actor.complete-archive-parts.v1"
        and manifest["local_archive_within_reserved_envelope"] is True
        and [row["name"] for row in manifest["parts"]] == common.PART_NAMES,
        "Complete original 16-part archive required; an over-budget subset cannot qualify")
    archive_path = destination / "COMPLETE_ORIGINAL.tar.gz"; offset = 0
    with archive_path.open("xb") as target:
        for i, row in enumerate(manifest["parts"]):
            source = t.regular(artifacts, row["name"]); end = manifest["archive_bytes"] * (i + 1) // len(common.PART_NAMES)
            t.require(row["offset"] == offset == manifest["archive_bytes"] * i // len(common.PART_NAMES)
                and source.stat().st_size == row["bytes"] == end - offset
                and 0 < row["bytes"] <= 8 * 2**20 and t.sha(source) == row["sha256"], "Original part coverage/hash differs")
            with source.open("rb") as incoming:
                shutil.copyfileobj(incoming, target, 1048576)
            offset = end
        target.flush(); os.fsync(target.fileno())
    t.sync_dir(destination)
    t.require(offset == manifest["archive_bytes"] <= 127 * 2**20 and t.sha(archive_path) == manifest["archive_sha256"],
              "Whole original archive bytes differ")
    raw = destination / "raw"; raw.mkdir(); t.sync_dir(destination)
    with tarfile.open(archive_path, "r:gz") as stream:
        members = stream.getmembers(); names = set()
        t.require(len(members) <= 100000, "Original raw population exceeds transport bound")
        for member in members:
            t.safe_name(member.name)
            t.require(member.isfile() and member.name not in names and member.size >= 0, "Unsafe or duplicate raw member")
            names.add(member.name)
        t.require(sum(m.size for m in members) + offset + stored_bytes <= common.STORAGE_BYTES,
                  "Full raw/archive/copy retention exceeds declared storage")
        for member in members:
            output_path = raw / member.name; output_path.parent.mkdir(parents=True, exist_ok=True)
            incoming = stream.extractfile(member); t.require(incoming is not None, "Original raw member unreadable")
            with incoming, output_path.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing, 1048576); outgoing.flush(); os.fsync(outgoing.fileno())
            t.sync_dir(output_path.parent)
            t.require(output_path.stat().st_size == member.size, "Original raw member truncated")
    index_path = t.regular(raw, "COMPLETE_TREE.json")
    t.require(t.sha(index_path) == manifest["complete_tree_sha256"], "Original complete index differs")
    index = t.read_json(index_path)
    t.require(index["schema"] == "hepta.complete-tree-index.v1" and index["index_excludes_only_itself"] is True
              and index["failure_prefix_files_filtered"] is False, "Original failed prefix was filtered")
    rows = {row["path"]: row for row in index["files"]}; actual = common.complete_inventory(raw, t)
    t.require(len(rows) == len(index["files"]) and names == set(rows) | {"COMPLETE_TREE.json"}
        and len(names) == manifest["raw_regular_files"]
        and [row for row in actual if row["path"] != "COMPLETE_TREE.json"] == sorted(index["files"], key=lambda row: row["path"])
        and sum(row["bytes"] for row in rows.values()) == manifest["raw_bytes_excluding_index"], "Full raw set/hash/bytes differ")
    return raw, {"archive_bytes": offset, "archive_sha256": t.sha(archive_path), "raw_regular_files": len(names),
        "raw_bytes_including_index": sum(row["bytes"] for row in actual), "complete_tree_sha256": t.sha(index_path),
        "all_raw_bytes_and_exact_set_verified": True}


def resource_admission(raw, artifacts, receipt, result, archive_info, config, t):
    resource_path = raw / "RESOURCE_ADMISSION.json"
    if not resource_path.is_file():
        t.require(not result["scientific_exit_succeeded"], "Successful science lacks dispatch resource observation")
        return {"recorded_resource_gates_verified": False, "missing_resource_observation_not_replaced_with_zero": True}
    resources = t.read_json(t.regular(raw, "RESOURCE_ADMISSION.json"))
    t.require(resources["minimum_free_disk_bytes"] == config["minimum_free_disk_bytes"] == 8 * 2**30
        and resources["task_storage_budget_bytes"] == config["task_storage_budget_bytes"] == common.STORAGE_BYTES
        and set(resources["free_disk_bytes"]) == {"raw_filesystem", "working_filesystem"}, "Resource declaration changed")
    disk_ok = all(type(n) is int and n >= 8 * 2**30 for n in resources["free_disk_bytes"].values())
    outer = result["outer_wall_seconds_before_result"]
    time_ok = type(outer) in (int, float) and 0 <= outer <= 600
    t.require(result["provider_wall_limit_seconds"] == 600 and result["scientific_process_limit_seconds"] == 480,
              "Original task time limit changed")
    if result["scientific_process_started"]:
        seconds = result["scientific_wall_seconds"]
        time_ok = time_ok and type(seconds) in (int, float) and 0 <= seconds <= 480
    before_result = sum(row["bytes"] for row in receipt["outputs"]["files"]
                        if row["name"] not in ("PAIRED_RESULT.json", "hepta-execution-manifest.json"))
    actual = archive_info["raw_bytes_including_index"] + archive_info["archive_bytes"] + before_result
    after_provider = actual + (artifacts / "PAIRED_RESULT.json").stat().st_size
    after_provider += (artifacts / "hepta-execution-manifest.json").stat().st_size
    t.require(result["raw_plus_archive_plus_export_storage_bytes_before_result"] == actual
              and result["storage_within_budget_before_final_metadata"] == (actual <= common.STORAGE_BYTES)
              and result["task_storage_budget_bytes"] == common.STORAGE_BYTES, "Original producer storage accounting differs")
    passed = disk_ok and time_ok and after_provider <= common.STORAGE_BYTES
    t.require(not result["scientific_exit_succeeded"] or passed, "Scientific success exceeded its complete resource gate")
    return {"recorded_resource_gates_verified": passed, "original_producer_storage_before_result_bytes": actual,
        "original_producer_storage_after_provider_working_manifest_bytes": after_provider,
        "provider_stdout_charged_to_export_not_assumed_in_working": True,
        "private_predecessor_mount_or_reconstruction_used": False}


def retain(args):
    common.require(common.sha(common.__file__) == COMMON_SHA, "Reviewed pure-file common module changed")
    destination = Path(args.destination).resolve(); destination.mkdir(parents=True, exist_ok=False)
    t = common.load_module(args.transport_primitives, common.TRANSPORT, "pinned_actor_transport16")
    t.sync_dir(destination.parent); t.sync_dir(destination)
    complete_retained = False; copied = []; metadata = []; stage = "original_receipts"
    try:
        originals = (("ORIGINAL_PLAN.json", args.original_plan), ("ORIGINAL_ACK.json", args.original_ack),
            ("ORIGINAL_COLLECT.json", args.original_collect), ("ORIGINAL_SUBMITTED_SOURCE.py", args.submitted_source))
        for name, path in originals:
            t.copy_file(Path(path).resolve(), destination / name)
        config = common.source_configuration(destination / "ORIGINAL_SUBMITTED_SOURCE.py")
        receipt, binding = common.official_binding(*(t.read_json(destination / name) for name, _ in originals[:3]),
            config, t.sha(destination / "ORIGINAL_SUBMITTED_SOURCE.py"), t)
        stage = "all_original_provider_outputs"
        cache = Path(args.download_root).resolve() if args.download_root else Path(receipt["outputs"]["directory"]).resolve()
        common.complete_inventory(cache, t)
        copied, metadata, metadata_binding = t.copy_outputs(receipt, destination, args.download_root)
        artifacts = destination / "artifacts"
        claim, result, manifest = [t.read_json(artifacts / n) for n in ("PROVIDER_INTENT.json", "PAIRED_RESULT.json", "ARCHIVE_MANIFEST.json")]
        t.require(claim["schema"] == "hepta.dynamic-actor.kaggle-original-intent.v1"
                  and all(claim[key] == value for key, value in config.items())
                  and claim["private_predecessor_mount_used"] is False, "Original CONFIG and actual provider claim differ")
        t.require(result["schema"] == "hepta.dynamic-actor.kaggle-original-envelope.v1"
            and result["protocol_sha256"] == manifest["protocol_sha256"] == common.PROTOCOL
            and result["source_manifest_sha256"] == manifest["source_manifest_sha256"] == common.SOURCE
            and result["execution_key"] == manifest["execution_key"] == config["execution_key"]
            and result["environment_sha256"] == common.ENVIRONMENT and result["study_archive_sha256"] == common.STUDY
            and result["archive_manifest_sha256"] == t.sha(artifacts / "ARCHIVE_MANIFEST.json")
            and result["archive_sha256"] == manifest["archive_sha256"] and result["archive_bytes"] == manifest["archive_bytes"]
            and result["original_task_sha256"] == manifest["original_task_sha256"], "Original study/archive/task binding differs")
        stage = "complete_raw_archive"
        stored = sum(row["bytes"] for row in common.complete_inventory(destination, t))
        raw, archive_info = reconstruct(artifacts, destination, manifest, stored, t)
        t.require(t.sha(t.regular(raw, "TRANSPORT_CLAIM.json")) == t.sha(artifacts / "PROVIDER_INTENT.json"), "Archived claim differs")
        envelope = t.read_json(t.regular(raw, "ENVELOPE.json"))
        t.require(all(result[key] == value for key, value in envelope.items())
                  and manifest["scientific_exit_succeeded"] == result["scientific_exit_succeeded"], "Archived envelope differs")
        complete_retained = True; stage = "actual_resource_admission"
        resources = resource_admission(raw, artifacts, receipt, result, archive_info, config, t)
        stage = "sealed_new_scientific_admission"
        science = common.scientific_admission(raw, config, result, t)
        if science["scientific_files_qualified"]:
            t.require(resources["recorded_resource_gates_verified"] is True and receipt["outcome"]["compute_succeeded"] is True
                and receipt["receipts"]["observation"]["remote_state"] == "COMPLETE", "Science lacks original completion/resources")
        report = {"schema": SCHEMA, "status": "original_complete_retained", "binding": binding, **archive_info, **resources, **science,
            "protocol_sha256": common.PROTOCOL, "source_manifest_sha256": common.SOURCE, "environment_sha256": common.ENVIRONMENT,
            "execution_key": config["execution_key"], "mode": "ancestor", "ancestor": config["ancestor"],
            "original_receipts": {name: {"sha256": t.sha(destination / name), "bytes": (destination / name).stat().st_size} for name, _ in originals},
            "all_original_provider_outputs_and_logs_verified": True, "provider_files": copied,
            "controller_cache_metadata": metadata, "controller_cache_binding": metadata_binding,
            "actual_controller_metadata_bytes": sum(row["bytes"] for row in metadata), "actual_controller_metadata_files": len(metadata),
            "complete_cache_exact_set_verified": True, "actual_provider_export_bytes": sum(row["bytes"] for row in copied),
            "actual_provider_export_files": len(copied), "complete_retention_verified": True,
            "extra_provider_artifacts_preserved": sorted(set(row["name"] for row in receipt["outputs"]["files"])
                - common.DECLARED - {"hepta-execution-manifest.json"}), "provider_original_single_task_binding_verified": True,
            "original_execute_and_attempted_ledger_admitted": False, "overall_execution_qualification": False,
            "native_variance_or_training_benefit_claimed": False, "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0,
            "retainer_source_sha256": t.sha(__file__), "common_source_sha256": t.sha(common.__file__),
            "pinned_transport_primitives_sha256": common.TRANSPORT}
        report_size = len((json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
        t.require(sum(row["bytes"] for row in common.complete_inventory(destination, t)) + report_size <= common.STORAGE_BYTES,
                  "Whole retained copy plus receipt exceeds local storage gate")
        t.save_json(destination / "VERIFIED.json", report)
        print(json.dumps({key: report[key] for key in ("status", "binding", "complete_retention_verified",
              "scientific_files_qualified", "overall_execution_qualification")}, sort_keys=True))
        return report
    except BaseException as error:
        t.save_json(destination / "RETENTION_FAILED.json", {"schema": SCHEMA, "status": "not_admitted", "stage": stage,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "copied_original_outputs": copied, "copied_controller_metadata": metadata,
            "complete_retention_verified": complete_retained, "scientific_files_qualified": False,
            "all_existing_original_input_and_copied_prefix_bytes_preserved": True,
            "overall_execution_qualification": False, "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original-plan", "original-ack", "original-collect", "submitted-source", "transport-primitives", "destination"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--download-root", help="Complete original cache mirror, with all provider outputs and router sidecars")
    retain(parser.parse_args())
