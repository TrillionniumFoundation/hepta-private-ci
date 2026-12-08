"""Retain one original diagnostic task; complete provider bytes and raw prefix.

This gate does not admit the official attempted ledger. A separate original
execute/ACK/event-history gate creates ADMITTED_TASK only after all conditions.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import traceback

import paired_diagnostic_retention_common_v1 as common

SCHEMA = "hepta.paired-diagnostic.original-kaggle-retention.v1"


def reconstruct(artifacts, destination, manifest, stored_bytes, t):
    t.require(manifest["schema"] == "hepta.paired-diagnostic.complete-archive-parts.v1"
        and manifest["local_archive_within_reserved_envelope"] is True
        and [r["name"] for r in manifest["parts"]] == common.PART_NAMES,
        "Complete normal 26-part archive is required; no resource-failure subset is admitted")
    archive_path = destination / "COMPLETE_ORIGINAL.tar.gz"; offset = 0
    with archive_path.open("xb") as target:
        for i, row in enumerate(manifest["parts"]):
            source = t.regular(artifacts, row["name"]); end = manifest["archive_bytes"] * (i + 1) // 26
            t.require(row["offset"] == offset == manifest["archive_bytes"] * i // 26
                and source.stat().st_size == row["bytes"] == end-offset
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
        t.require(len(members) <= 100000, "Original raw member population exceeds transport bound")
        for member in members:
            t.safe_name(member.name)
            t.require(member.isfile() and member.name not in names and member.size >= 0, "Unsafe or duplicate original member")
            names.add(member.name)
        t.require(sum(m.size for m in members) + offset + stored_bytes <= common.STORAGE_BYTES,
                  "Complete local raw/archive/copy retention exceeds its original gate")
        for member in members:
            destination_path = raw / member.name; destination_path.parent.mkdir(parents=True, exist_ok=True)
            incoming = stream.extractfile(member); t.require(incoming is not None, "Original raw member unavailable")
            with incoming, destination_path.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing, 1048576); outgoing.flush(); os.fsync(outgoing.fileno())
            t.sync_dir(destination_path.parent)
            t.require(destination_path.stat().st_size == member.size, "Original raw member truncated")
    index_path = t.regular(raw, "COMPLETE_TREE.json")
    t.require(t.sha(index_path) == manifest["complete_tree_sha256"], "Original complete tree index changed")
    index = t.read_json(index_path)
    t.require(index["schema"] == "hepta.complete-tree-index.v1" and index["index_excludes_only_itself"] is True
        and index["failure_prefix_files_filtered"] is False, "Original failed prefix was filtered")
    rows = {r["path"]: r for r in index["files"]}
    actual = common.complete_inventory(raw, t)
    t.require(len(rows) == len(index["files"]) and names == set(rows) | {"COMPLETE_TREE.json"}
        and len(names) == manifest["raw_regular_files"]
        and [r for r in actual if r["path"] != "COMPLETE_TREE.json"] == sorted(index["files"], key=lambda r: r["path"])
        and sum(r["bytes"] for r in rows.values()) == manifest["raw_bytes_excluding_index"], "Full raw set/hash/bytes differ")
    return raw, {"archive_bytes": offset, "archive_sha256": t.sha(archive_path), "raw_regular_files": len(names),
        "raw_bytes_including_index": sum(r["bytes"] for r in actual), "complete_tree_sha256": t.sha(index_path),
        "all_raw_bytes_and_exact_set_verified": True}


def resource_admission(raw, artifacts, receipt, result, archive_info, config, t):
    resources = t.read_json(t.regular(raw, "RESOURCE_ADMISSION.json"))
    t.require(resources["minimum_free_disk_bytes"] == 8 * 2**30
        and resources["task_storage_budget_bytes"] == common.STORAGE_BYTES
        and resources["all_input_reconstructions_and_mounts_also_charged"] is True
        and set(resources["free_disk_bytes"]) == {"raw_filesystem", "working_filesystem"}
        and all(type(n) is int and n >= 8 * 2**30 for n in resources["free_disk_bytes"].values()),
        "Dispatch free disk or original complete storage budget differs")
    outer = result["outer_wall_seconds_before_result"]
    t.require(type(outer) in (int, float) and 0 <= outer <= 600
        and result["provider_wall_limit_seconds"] == 600 and result["scientific_process_limit_seconds"] == 480,
        "Original task exceeded its total recorded time gate")
    if result["scientific_process_started"]:
        seconds = result["scientific_wall_seconds"]
        t.require(type(seconds) in (int, float) and 0 <= seconds <= 480, "Scientific child exceeded its time gate")
    storage = t.read_json(t.regular(raw, "REFERENCE_INPUT_STORAGE.json"))
    mounted = storage["mounted_input_regular_bytes"]
    if storage["input_mount_inventory_complete"] is not True:
        t.require(not result["scientific_exit_succeeded"] and result["input_mount_inventory_complete"] is False
            and mounted is None and result["mounted_input_storage_bytes"] is None
            and result["raw_plus_archive_plus_export_plus_all_inputs_storage_bytes_before_result"] is None
            and result["storage_within_budget_before_final_metadata"] is False,
            "An incomplete input observation was converted into a successful complete-storage claim")
        return {"original_producer_storage_before_result_bytes": None, "mounted_input_bytes": None,
            "known_total_owned_storage_bytes_lower_bound": result["known_total_owned_storage_bytes_lower_bound"],
            "input_mount_inventory_complete": False, "recorded_resource_gates_verified": False}
    if (raw / "MOUNT_OBSERVATION.json").is_file():
        observation = t.read_json(raw / "MOUNT_OBSERVATION.json")
        t.require(observation["inventory_complete"] is True and observation["symlinks_special_files_or_read_errors"] == []
            and mounted == observation["all_input_regular_bytes"]
            and mounted == sum(r["bytes"] for r in observation["all_input_regular_files"]),
            "Incomplete mount enumeration cannot certify complete input storage")
    else:
        t.require(mounted == 0 and not result["scientific_process_started"], "Missing actual input inventory after science")
    parent = storage["verified_parent_reconstruction_bytes"]
    t.require(parent == sum(r["bytes"] for r in storage["verified_parent_reconstruction_files"]), "Original reconstructed input charge differs")
    working_before_result = sum(r["bytes"] for r in receipt["outputs"]["files"]
                               if r["name"] not in ("PAIRED_RESULT.json", "hepta-execution-manifest.json"))
    actual = archive_info["raw_bytes_including_index"] + archive_info["archive_bytes"] + working_before_result + mounted + parent
    after_provider_manifest = actual + (artifacts / "PAIRED_RESULT.json").stat().st_size
    after_provider_manifest += (artifacts / "hepta-execution-manifest.json").stat().st_size
    t.require(result["input_mount_inventory_complete"] is True
        and result["known_total_owned_storage_bytes_lower_bound"] == actual
        and result["mounted_input_storage_bytes"] == mounted
        and result["verified_parent_reconstruction_storage_bytes"] == parent
        and result["raw_plus_archive_plus_export_plus_all_inputs_storage_bytes_before_result"] == actual
        and result["storage_within_budget_before_final_metadata"] is True
        and result["task_storage_budget_bytes"] == common.STORAGE_BYTES
        and after_provider_manifest <= common.STORAGE_BYTES,
        "Complete original raw/archive/export/mount/reconstruction storage exceeds its gate or changed")
    return {"original_producer_storage_before_result_bytes": actual, "mounted_input_bytes": mounted,
            "original_producer_storage_after_provider_working_manifest_bytes": after_provider_manifest,
            "provider_stdout_charged_to_export_not_assumed_in_working": True,
            "verified_parent_reconstruction_bytes": parent, "recorded_resource_gates_verified": True}


def retain(args):
    destination = Path(args.destination).resolve(); destination.mkdir(parents=True, exist_ok=False)
    t = common.load_module(args.transport_primitives, common.TRANSPORT, "pinned_prior_transport_primitives")
    t.sync_dir(destination.parent); t.sync_dir(destination)
    complete_retained = False; copied = []; metadata = []; stage = "original_receipts"
    try:
        names = (("ORIGINAL_PLAN.json", args.original_plan), ("ORIGINAL_ACK.json", args.original_ack),
                 ("ORIGINAL_COLLECT.json", args.original_collect), ("ORIGINAL_SUBMITTED_SOURCE.py", args.submitted_source))
        for name, path in names:
            t.copy_file(Path(path).resolve(), destination / name)
        config = common.source_configuration(destination / "ORIGINAL_SUBMITTED_SOURCE.py")
        receipt, binding = t.official_binding(*(t.read_json(destination / name) for name, _ in names[:3]),
                                              config, t.sha(destination / "ORIGINAL_SUBMITTED_SOURCE.py"))
        intent = receipt["intent"]
        sources = intent["kaggle_kernel_sources"]
        t.require(sources == [config["kernel_source"]], "Official original input references do not name the one frozen source version")
        stage = "all_original_provider_outputs"
        cache = Path(args.download_root).resolve() if args.download_root else Path(receipt["outputs"]["directory"]).resolve()
        common.complete_inventory(cache, t)  # Fail on unreadable directories, links or special files before exact-set admission.
        copied, metadata, metadata_binding = t.copy_outputs(receipt, destination, args.download_root)
        artifacts = destination / "artifacts"
        claim, result, manifest = [t.read_json(artifacts / n) for n in ("PROVIDER_INTENT.json", "PAIRED_RESULT.json", "ARCHIVE_MANIFEST.json")]
        expected_claim = {"schema": "hepta.paired-diagnostic.original-provider-intent.v1", **{k: config[k] for k in
            ("execution_key", "logical_task_id", "logical_label", "mode", "ancestor", "arm", "step", "protocol_sha256",
             "source_manifest_sha256", "study_archive_sha256", "kernel_source", "parent_provider_request_id")},
            "provider": "kaggle", "account": "qiqian", "accelerator": "cpu", "kaggle_internet": True,
            "kernel_source_is_explicit_original_version": True, "automatic_retry": False,
            "controller_small_receipts_via_exact_source_CONFIG": True, "private_checkpoint_public_upload": False}
        t.require(claim == expected_claim, "Original submitted CONFIG and provider intent differ")
        t.require(result["schema"] == "hepta.paired-diagnostic.kaggle-original-envelope.v1"
            and result["protocol_sha256"] == manifest["protocol_sha256"] == common.PROTOCOL
            and result["source_manifest_sha256"] == manifest["source_manifest_sha256"] == common.SOURCE
            and result["execution_key"] == manifest["execution_key"] == config["execution_key"]
            and result["environment_sha256"] == common.ENVIRONMENT and result["study_archive_sha256"] == common.STUDY
            and result["archive_manifest_sha256"] == t.sha(artifacts / "ARCHIVE_MANIFEST.json")
            and result["archive_sha256"] == manifest["archive_sha256"] and result["archive_bytes"] == manifest["archive_bytes"]
            and result["original_task_sha256"] == manifest["original_task_sha256"], "Original archive/study/task binding differs")
        stage = "complete_raw_archive"
        stored = sum(r["bytes"] for r in common.complete_inventory(destination, t))
        raw, archive_info = reconstruct(artifacts, destination, manifest, stored, t)
        t.require(t.sha(t.regular(raw, "TRANSPORT_CLAIM.json")) == t.sha(artifacts / "PROVIDER_INTENT.json"), "Archived claim differs")
        envelope = t.read_json(t.regular(raw, "ENVELOPE.json"))
        t.require(all(result[k] == v for k, v in envelope.items())
            and manifest["scientific_exit_succeeded"] == result["scientific_exit_succeeded"], "Archived execution envelope differs")
        complete_retained = True; stage = "recorded_resources_and_input_storage"
        resources = resource_admission(raw, artifacts, receipt, result, archive_info, config, t)
        stage = "sealed_scientific_and_cold_input_admission"
        science = common.scientific_admission(raw, config, result, t)
        if science["scientific_files_qualified"]:
            t.require(receipt["outcome"]["compute_succeeded"] is True
                and receipt["receipts"]["observation"]["remote_state"] == "COMPLETE", "Scientific success lacks original provider completion")
        report = {"schema": SCHEMA, "status": "original_complete_retained", "binding": binding, **archive_info, **resources, **science,
            "protocol_sha256": common.PROTOCOL, "source_manifest_sha256": common.SOURCE, "environment_sha256": common.ENVIRONMENT,
            "execution_key": config["execution_key"], "mode": config["mode"], "ancestor": config["ancestor"], "arm": config["arm"], "step": config["step"],
            "original_receipts": {n: {"sha256": t.sha(destination / n), "bytes": (destination / n).stat().st_size} for n, _ in names},
            "all_original_provider_outputs_and_logs_verified": True, "provider_files": copied,
            "controller_cache_metadata": metadata, "controller_cache_binding": metadata_binding,
            "actual_controller_metadata_bytes": sum(r["bytes"] for r in metadata), "actual_controller_metadata_files": len(metadata),
            "complete_cache_exact_set_verified": True, "actual_provider_export_bytes": sum(r["bytes"] for r in copied),
            "actual_provider_export_files": len(copied), "complete_retention_verified": True,
            "extra_provider_artifacts_preserved": sorted(set(r["name"] for r in receipt["outputs"]["files"]) - common.DECLARED - {"hepta-execution-manifest.json"}),
            "provider_original_single_task_binding_verified": True,
            "original_execute_and_attempted_ledger_admitted": False, "overall_original_task_admitted": False,
            "training_superiority_or_generalization_claimed": False, "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0,
            "retainer_source_sha256": t.sha(__file__), "common_source_sha256": t.sha(common.__file__),
            "pinned_transport_primitives_sha256": common.TRANSPORT}
        report_size = len((json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
        t.require(sum(r["bytes"] for r in common.complete_inventory(destination, t)) + report_size <= common.STORAGE_BYTES,
                  "Whole retained copy plus final receipt exceeds local storage budget")
        t.save_json(destination / "VERIFIED.json", report)
        print(json.dumps({k: report[k] for k in ("status", "binding", "complete_retention_verified", "scientific_files_qualified", "overall_original_task_admitted")}, sort_keys=True))
        return report
    except BaseException as error:
        t.save_json(destination / "RETENTION_FAILED.json", {"schema": SCHEMA, "status": "not_admitted", "stage": stage,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "copied_original_outputs": copied, "copied_controller_metadata": metadata,
            "complete_retention_verified": complete_retained, "scientific_files_qualified": False,
            "all_existing_original_inputs_and_copy_prefix_preserved": True, "overall_original_task_admitted": False,
            "scientific_optimizer_updates": None, "no_zero_update_inference_from_missing_success_receipt": True,
            "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original-plan", "original-ack", "original-collect", "submitted-source", "transport-primitives", "destination"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--download-root", help="Complete original official cache mirror, including both controller sidecars")
    retain(parser.parse_args())
