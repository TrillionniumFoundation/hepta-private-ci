"""Focused file-only checks, never provider submissions or neural qualification.

Exercises actual producer partitioning with two complete synthetic failure
prefixes, including unknown input storage, and verifies original cache metadata
compatibility plus the six prepared original source configurations.
"""
import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tarfile
from types import SimpleNamespace

import paired_diagnostic_retention_common_v1 as c
import retain_paired_diagnostic_kaggle_v1 as retainer
import admit_paired_diagnostic_original_v1 as admission

HERE = Path(__file__).resolve().parent


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2); stream.write("\n")


def producer_functions():
    path = HERE / "paired_diagnostic_kaggle_envelope_v1.py.in"
    c.require(c.sha(path) == c.TEMPLATE, "Reviewed operational producer changed")
    names = {"require", "sha", "fsync_directory", "write_bytes", "encoded", "write_json", "safe_relative", "inventory", "export_archive"}
    tree = ast.parse(path.read_bytes())
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    c.require({node.name for node in functions} == names, "Missing exact file-only producer function")
    namespace = {"hashlib": hashlib, "json": json, "os": os, "Path": Path, "PurePosixPath": PurePosixPath,
        "shutil": shutil, "stat": stat, "PART_COUNT": 26, "MAX_PART_BYTES": 8 * 2**20,
        "MAX_ARCHIVE_BYTES": 127 * 2**20, "MAX_EXPORT_BYTES": 128 * 2**20, "MAX_EXPORT_FILES": 32,
        "METADATA_RESERVE_BYTES": 2**20}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


def failure_fixture(root, mount_complete, t, api):
    root.mkdir(); raw = root / "raw"; raw.mkdir(); cache = root / "cache"
    artifacts = cache / "artifacts"; artifacts.mkdir(parents=True); (cache / "logs").mkdir()
    source = HERE / "paired_diagnostic_operations_draft_v1/task-00/source.py"
    config = c.source_configuration(source)
    claim = {"schema": "hepta.paired-diagnostic.original-provider-intent.v1", **{k: config[k] for k in
        ("execution_key", "logical_task_id", "logical_label", "mode", "ancestor", "arm", "step", "protocol_sha256",
         "source_manifest_sha256", "study_archive_sha256", "kernel_source", "parent_provider_request_id")},
        "provider": "kaggle", "account": "qiqian", "accelerator": "cpu", "kaggle_internet": True,
        "kernel_source_is_explicit_original_version": True, "automatic_retry": False,
        "controller_small_receipts_via_exact_source_CONFIG": True, "private_checkpoint_public_upload": False}
    put(raw / "TRANSPORT_CLAIM.json", claim); put(artifacts / "PROVIDER_INTENT.json", claim)
    put(raw / "ORIGINAL_CONFIG.json", config)
    put(raw / "SYNTHETIC_FILE_ONLY_FIXTURE.json", {"synthetic": True, "provider_calls": 0, "neural_calls": 0,
        "purpose": "retention of a failed prefix; not an actual submission, model result or successful mount"})
    put(raw / "RESOURCE_ADMISSION.json", {"minimum_free_disk_bytes": 8 * 2**30, "task_storage_budget_bytes": 2 * 2**30,
        "free_disk_bytes": {"raw_filesystem": 9 * 2**30, "working_filesystem": 9 * 2**30},
        "all_input_reconstructions_and_mounts_also_charged": True, "synthetic_resource_values_not_host_observations": True})
    if mount_complete:
        put(raw / "MOUNT_OBSERVATION.json", {"inventory_complete": True, "symlinks_special_files_or_read_errors": [],
            "all_input_regular_files": [], "all_input_regular_bytes": 0, "synthetic_empty_mount_observation": True})
    put(raw / "REFERENCE_INPUT_STORAGE.json", {"mounted_input_regular_bytes": 0 if mount_complete else None,
        "input_mount_inventory_complete": mount_complete, "known_input_regular_bytes_lower_bound": 0,
        "verified_parent_reconstruction_files": [], "verified_parent_reconstruction_bytes": 0,
        "only_verified_original_parent_inputs_excluded_from_new_export": False, "parent_complete_retention_is_independent": True})
    (raw / "ENVELOPE_FAILURE.txt").write_text("SYNTHETIC failure before model construction; no original execution occurred.\n")
    result = {**claim, "schema": "hepta.paired-diagnostic.kaggle-original-envelope.v1", "environment_sha256": c.ENVIRONMENT,
        "provider_wall_limit_seconds": 600, "scientific_process_limit_seconds": 480,
        "scientific_process_started": False, "scientific_returncode": None, "scientific_timeout": False,
        "scientific_exit_succeeded": False, "original_task_sha256": None,
        "envelope_exception": "SYNTHETIC pre-neural input failure", "synthetic_fixture": True}
    put(raw / "ENVELOPE.json", result)
    raw_rows = api["inventory"](raw)
    put(raw / "COMPLETE_TREE.json", {"schema": "hepta.complete-tree-index.v1", "index_excludes_only_itself": True,
        "files": raw_rows, "failure_prefix_files_filtered": False})
    archive = root / "ORIGINAL_SYNTHETIC.tar.gz"
    with tarfile.open(archive, "x:gz") as stream:
        for path in sorted(raw.iterdir()):
            stream.add(path, arcname=path.name, recursive=False)
    manifest = {"schema": "hepta.paired-diagnostic.complete-archive-parts.v1",
        "execution_key": config["execution_key"], "logical_label": config["logical_label"],
        "protocol_sha256": c.PROTOCOL, "source_manifest_sha256": c.SOURCE,
        "complete_tree_sha256": c.sha(raw / "COMPLETE_TREE.json"), "raw_regular_files": len(raw_rows)+1,
        "raw_bytes_excluding_index": sum(r["bytes"] for r in raw_rows),
        "all_original_success_or_failure_prefix_bytes_archived": True,
        "scientific_exit_succeeded": False, "original_task_sha256": None, "synthetic_fixture": True}
    api["export_archive"](archive, artifacts, manifest); put(artifacts / "ARCHIVE_MANIFEST.json", manifest)
    known = sum(r["bytes"] for r in api["inventory"](raw)) + archive.stat().st_size
    known += sum(r["bytes"] for r in api["inventory"](artifacts))
    result.update(archive_manifest_sha256=c.sha(artifacts / "ARCHIVE_MANIFEST.json"),
        archive_sha256=manifest["archive_sha256"], archive_bytes=manifest["archive_bytes"],
        input_mount_inventory_complete=mount_complete, mounted_input_storage_bytes=0 if mount_complete else None,
        known_total_owned_storage_bytes_lower_bound=known, verified_parent_reconstruction_storage_bytes=0,
        raw_plus_archive_plus_export_plus_all_inputs_storage_bytes_before_result=known if mount_complete else None,
        task_storage_budget_bytes=c.STORAGE_BYTES, storage_within_budget_before_final_metadata=mount_complete,
        outer_wall_seconds_before_result=1.0)
    put(artifacts / "PAIRED_RESULT.json", result)
    request_id = "hc-synthetic-file-only-no-provider-call"
    execution = {"schema": "hepta-artifact-manifest-v1", "request_id": request_id,
                 "files": api["inventory"](artifacts), "synthetic_fixture": True}
    put(artifacts / "hepta-execution-manifest.json", execution)
    stdout = b"SYNTHETIC file-only log: zero provider calls, zero model construction.\n"
    (cache / "logs/stdout.log").write_bytes(stdout); log_sha = hashlib.sha256(stdout).hexdigest()
    original = t.read_json(HERE / "paired_kaggle_operations_v1/part-0/ROUTER_COLLECT.json")["result"]
    packet = copy.deepcopy(original)
    packet.update(request_id=config["execution_key"], provider_request_id=request_id, state="COLLECTED", synthetic_file_fixture=True)
    packet["intent"] = {"accelerator": "cpu", "artifacts": sorted(c.DECLARED), "kaggle_private": True, "kaggle_internet": True,
        "requested_account": "qiqian", "requested_provider": "kaggle", "source_sha256": c.sha(source), "timeout": 600,
        "kaggle_kernel_sources": [config["kernel_source"]]}
    packet["execution_source"] = {"original_sha256": c.sha(source), "sha256": hashlib.sha256(b"SYNTHETIC_NOT_EXECUTED").hexdigest()}
    observation = {**packet["receipts"]["observation"], "request_id": request_id, "kernel_id": 900000001,
        "notebook_ref": "alexqipku/synthetic-file-only-not-submitted", "notebook_version": 1, "remote_state": "COMPLETE",
        "submission_state": "ACCEPTED", "remote_submission_state": "ACKNOWLEDGED", "remote_effect_unknown": False,
        "identity_verified": True}
    packet["receipts"]["observation"] = observation
    packet["outcome"] = {"provider_terminal_state": "COMPLETE", "compute_succeeded": True, "synthetic_fixture": True}
    packet["outputs"] = {"directory": str(cache.resolve()), "files": [{"name": r["path"], "path": str((artifacts/r["path"]).resolve()),
        "bytes": r["bytes"], "sha256": r["sha256"]} for r in api["inventory"](artifacts)],
        "logs": {"stdout": {"path": str((cache / "logs/stdout.log").resolve()), "complete": True, "redacted": False,
            "bytes": len(stdout), "sha256": log_sha, "provider_snapshot_sha256": log_sha}}, "missing_expected_artifacts": []}
    page = {"request_id": request_id, "notebook_ref": observation["notebook_ref"], "notebook_version": 1,
        "text": stdout.decode(), "cursor": "0:0", "next_cursor": f"0:{len(stdout)}", "snapshot_bytes": len(stdout),
        "snapshot_sha256": log_sha, "redacted": False, "eof": True}
    put(cache / "logs/provider-log-pages.json", [page]); put(cache / "router-receipt.json", packet)
    for name, state in (("PLAN.json", "PLANNED"), ("ACK.json", "SUBMITTED"), ("COLLECT.json", "COLLECTED")):
        value = copy.deepcopy(packet); value["state"] = state
        put(root / name, {"ok": True, "result": value, "synthetic_file_fixture": True})
    output = root / "retained"
    args = SimpleNamespace(destination=str(output), original_plan=str(root / "PLAN.json"), original_ack=str(root / "ACK.json"),
        original_collect=str(root / "COLLECT.json"), submitted_source=str(source), download_root=None,
        transport_primitives=str(HERE / "retain_paired_global_kaggle_v2.py"))
    report = retainer.retain(args)
    c.require(report["complete_retention_verified"] and report["scientific_files_qualified"] is False
        and report["recorded_resource_gates_verified"] is mount_complete and report["scientific_optimizer_updates"] is None,
        "A complete failed-prefix transport was confused with science/resource success")
    c.require(common_file_rows(raw, t) == common_file_rows(output / "raw", t), "Synthetic failed prefix lost or changed bytes")
    if not mount_complete:
        c.require(report["mounted_input_bytes"] is None and report["original_producer_storage_before_result_bytes"] is None,
                  "Unknown mounted bytes were reported as zero")
    return {"case": "complete_empty_mount_failure" if mount_complete else "unknown_mount_failure",
        "synthetic_fixture": True, "complete_retention_verified": True, "scientific_files_qualified": False,
        "recorded_resource_gates_verified": report["recorded_resource_gates_verified"],
        "archive_sha256": report["archive_sha256"], "raw_files": report["raw_regular_files"],
        "retention_receipt_sha256": c.sha(output / "VERIFIED.json")}


def common_file_rows(path, transport):
    return c.complete_inventory(path, transport)


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("--output", required=True)
    args = parser.parse_args(); output = Path(args.output).resolve(); output.mkdir(parents=True, exist_ok=False)
    t = c.load_module(HERE / "retain_paired_global_kaggle_v2.py", c.TRANSPORT, "file_fixture_original_transport")
    checks = []
    for source in sorted((HERE / "paired_diagnostic_operations_draft_v1").glob("task-*/source.py")):
        config = c.source_configuration(source)
        checks.append({"case": "prepared_original_CONFIG", "execution_key": config["execution_key"], "source_sha256": c.sha(source),
                       "source_not_executed": True})
    old = HERE / "paired_kaggle_operations_v1/part-0/retained_local_cache_v2"
    original = t.read_json(old / "ORIGINAL_COLLECT.json")["result"]
    metadata, binding = t.cache_metadata(old, original)
    checks.append({"case": "actual_previous_cache_sidecar_compatibility", "original_data_not_new_science": True,
        "controller_metadata": metadata, "complete_original_stdout_snapshot_verified": binding["complete_provider_pages_match_original_stdout_bytes"]})
    api = producer_functions()
    for complete in (False, True):
        checks.append(failure_fixture(output / ("complete_mount" if complete else "unknown_mount"), complete, t, api))
    c.require("torch" not in sys.modules, "File-only checks imported Torch")
    put(output / "RESULT.json", {"status": "passed", "checks": checks,
        "common_source_sha256": c.sha(c.__file__), "retainer_source_sha256": c.sha(retainer.__file__),
        "admitter_source_sha256": c.sha(admission.__file__), "test_source_sha256": c.sha(__file__),
        "new_provider_calls": 0, "new_Torch_imports": 0, "new_neural_calls": 0, "new_optimizer_updates": 0,
        "actual_new_study_mount_or_scientific_qualification_claimed": False})
    print(json.dumps({"status": "passed", "checks": len(checks), "result_sha256": c.sha(output / "RESULT.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
