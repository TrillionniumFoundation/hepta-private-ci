"""Original-task and full-cohort admission for the finite-update diagnostic.

Modes task/updates/readouts are pure file operations. A full retained raw tree,
one original H execute, one ACKed provider submit and the sealed scientific gate
must agree. No provider query, model construction, retry or optimizer is used.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback

import paired_diagnostic_retention_common_v1 as common

RETAINER_SHA = "7d6330d109e3a208b14f9304e856c499ce826a5459ab6985e9b5cece46a382a3"
COMMON_SHA = "eca1680085f26e6e14bd8f77f7a656b134b8896b9369b6ce7d017e5ca379bc49"


def pin(path):
    return {"path": str(Path(path).resolve()), "bytes": Path(path).stat().st_size, "sha256": common.sha(path)}


def withdraw_publication(output, retained, t):
    final, pending = retained / "ADMITTED_TASK.json", retained / "ADMITTED_TASK.pending.json"
    candidate = output / "ADMISSION_CANDIDATE.json"
    if final.exists() and candidate.exists() and common.sha(final) == common.sha(candidate):
        common.require(not pending.exists(), "Cannot overwrite a preserved pending admission")
        os.rename(final, pending); t.sync_dir(retained)


def publish_admission(output, retained, receipt, t):
    """The final retained-root name is exposed only after complete durable-copy checks."""
    candidate, pending, final = (output / "ADMISSION_CANDIDATE.json",
        retained / "ADMITTED_TASK.pending.json", retained / "ADMITTED_TASK.json")
    common.require(not final.exists() and not pending.exists(), "Cannot overwrite any earlier admission or failed pending prefix")
    t.save_json(candidate, receipt)
    common.require(sum(r["bytes"] for r in common.complete_inventory(retained, t))
        + 2 * candidate.stat().st_size <= common.STORAGE_BYTES,
        "Complete pending/controller receipt copies exceed the retained task storage gate")
    try:
        t.copy_file(candidate, pending)  # fsync file and directory; hash and length checked before publication.
        common.require(common.sha(pending) == common.sha(candidate)
            and pending.stat().st_size == candidate.stat().st_size, "Complete pending admission bytes differ")
        os.rename(pending, final); t.sync_dir(retained)
    except BaseException:
        withdraw_publication(output, retained, t)
        raise


def original_operation(operation, transport):
    config = common.source_configuration(operation / "source.py")
    packets = [transport.read_json(transport.regular(operation, name))
               for name in ("ROUTER_PLAN.json", "ROUTER_ACK.json", "ROUTER_COLLECT.json")]
    official, binding = transport.official_binding(*packets, config, common.sha(operation / "source.py"))
    common.require(official["intent"]["kaggle_kernel_sources"] == [config["kernel_source"]]
        and official["receipts"]["observation"]["remote_state"] == "COMPLETE"
        and official["outcome"]["compute_succeeded"] is True, "Original task is unresolved, incomplete or has a different input version")
    return config, official, binding


def verify_retention(root, verified_sha, operation, config, official, binding, t, derived_admission_pin=None):
    report_path = t.regular(root, "VERIFIED.json")
    common.require(common.sha(report_path) == verified_sha, "Original retention receipt pin differs")
    report = t.read_json(report_path)
    common.require(report["schema"] == "hepta.paired-diagnostic.original-kaggle-retention.v1"
        and report["retainer_source_sha256"] == RETAINER_SHA and report["common_source_sha256"] == COMMON_SHA
        and report["pinned_transport_primitives_sha256"] == common.TRANSPORT and report["status"] == "original_complete_retained"
        and report["binding"] == binding and report["protocol_sha256"] == common.PROTOCOL
        and report["source_manifest_sha256"] == common.SOURCE and report["environment_sha256"] == common.ENVIRONMENT
        and all(report[k] is True for k in ("complete_retention_verified", "scientific_files_qualified", "all_raw_bytes_and_exact_set_verified",
            "recorded_resource_gates_verified", "provider_original_single_task_binding_verified", "complete_cache_exact_set_verified",
            "all_original_provider_outputs_and_logs_verified", "original_input_reference_verified")),
        "Original task lacks complete byte, input, resource or scientific-file admission")
    pairs = {"ORIGINAL_PLAN.json": "ROUTER_PLAN.json", "ORIGINAL_ACK.json": "ROUTER_ACK.json",
             "ORIGINAL_COLLECT.json": "ROUTER_COLLECT.json", "ORIGINAL_SUBMITTED_SOURCE.py": "source.py"}
    for retained, original in pairs.items():
        path = t.regular(root, retained)
        common.require(path.read_bytes() == t.regular(operation, original).read_bytes()
            and report["original_receipts"][retained] == {"sha256": common.sha(path), "bytes": path.stat().st_size},
            "Retained original official/source bytes differ from the sole operation")
    provider = {"artifacts/" + r["name"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in official["outputs"]["files"]}
    provider.update({"logs/" + name + ".log": {"bytes": r["bytes"], "sha256": r["sha256"]}
                     for name, r in official["outputs"]["logs"].items()})
    common.require({r["path"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in report["provider_files"]} == provider
        and len(provider) == len(report["provider_files"]) == report["actual_provider_export_files"] <= common.EXPORT_FILES
        and sum(r["bytes"] for r in provider.values()) == report["actual_provider_export_bytes"] <= common.EXPORT_BYTES,
        "Actual complete provider export population or resource charge changed")
    metadata, metadata_binding = t.cache_metadata(root, official)
    common.require(metadata == report["controller_cache_metadata"] and metadata_binding == report["controller_cache_binding"]
        and len(metadata) == report["actual_controller_metadata_files"] == 2
        and sum(r["bytes"] for r in metadata) == report["actual_controller_metadata_bytes"], "Original controller cache sidecars changed")
    for row in [*report["provider_files"], *metadata]:
        path = t.regular(root, row["path"])
        common.require(path.stat().st_size == row["bytes"] and common.sha(path) == row["sha256"], "Retained output byte changed")
    archive = t.regular(root, "COMPLETE_ORIGINAL.tar.gz")
    common.require(archive.stat().st_size == report["archive_bytes"] and common.sha(archive) == report["archive_sha256"],
                   "Complete retained original archive differs")
    raw = root / "raw"; index_path = t.regular(raw, "COMPLETE_TREE.json"); index = t.read_json(index_path)
    common.require(common.sha(index_path) == report["complete_tree_sha256"]
        and index["index_excludes_only_itself"] is True and index["failure_prefix_files_filtered"] is False,
        "Whole retained raw index differs")
    rows = common.complete_inventory(raw, t)
    common.require([r for r in rows if r["path"] != "COMPLETE_TREE.json"] == sorted(index["files"], key=lambda r: r["path"])
        and len(rows) == report["raw_regular_files"] and sum(r["bytes"] for r in rows) == report["raw_bytes_including_index"],
        "Original raw exact set/hash/bytes changed")
    all_rows = common.complete_inventory(root, t)
    expected = set(provider) | {r["path"] for r in metadata} | set(pairs) | {"VERIFIED.json", "COMPLETE_ORIGINAL.tar.gz"}
    expected |= {"raw/" + r["path"] for r in rows}
    if (root / "ADMITTED_TASK.json").exists():
        common.require(derived_admission_pin is not None
            and common.sha(t.regular(root, "ADMITTED_TASK.json")) == derived_admission_pin,
            "An unbound derived controller receipt was added to the retained task")
        expected.add("ADMITTED_TASK.json")
    common.require({r["path"] for r in all_rows} == expected and sum(r["bytes"] for r in all_rows) <= common.STORAGE_BYTES,
        "Retained task gained/lost files or exceeded its complete local storage budget")
    return report


def task_admission(entry, t, old_ledger, retainer, science_context=None):
    operation, root = Path(entry["operation_root"]).resolve(), Path(entry["retained_root"]).resolve()
    config, official, binding = original_operation(operation, t)
    execution = old_ledger.verify_original_execute(operation, config, official, t)
    report = verify_retention(root, entry["verified_sha256"], operation, config, official, binding, t,
                              entry.get("admission_sha256"))
    result = t.read_json(t.regular(root, "artifacts/PAIRED_RESULT.json"))
    manifest = t.read_json(t.regular(root, "artifacts/ARCHIVE_MANIFEST.json"))
    retainer.resource_admission(root / "raw", root / "artifacts", official, result, report, config, t)
    if science_context is None:
        common.scientific_admission(root / "raw", config, result, t)
        c, a, protocol = common.load_science(root / "raw/inputs/paired-diagnostic-v1")
    else:
        c, a, protocol = science_context
    task, science = a.verify_task(root / "raw/scientific_result", report["task_sha256"], protocol, common.PROTOCOL)
    common.require(report["task_sha256"] == result["original_task_sha256"] == manifest["original_task_sha256"]
        and all(task[k] == config[k] for k in ("execution_key", "logical_task_id", "mode", "ancestor", "arm", "step")),
        "Original official and scientific task identities differ")
    artifacts = sorted([{"path": r["name"], "bytes": r["bytes"], "sha256": r["sha256"]}
                        for r in official["outputs"]["files"]], key=lambda r: r["path"])
    artifact_sha = a.artifact_index(artifacts)
    receipt = {"schema": common.PROFILE + ".original-task-admitted", "status": "complete_original_task_admitted",
        "protocol_sha256": common.PROTOCOL, "source_manifest_sha256": common.SOURCE, "environment_sha256": common.ENVIRONMENT,
        **{k: task[k] for k in ("execution_key", "logical_task_id", "mode", "ancestor", "arm", "step", "counts")},
        "complete_retention_verified": True, "scientific_files_qualified": True, "official_original_task_admitted": True,
        "original_scientific_attempts": 1, "unresolved_or_failed_original_attempts": [],
        "scientific_task_sha256": report["task_sha256"], "complete_archive_sha256": report["archive_sha256"],
        "complete_archive_bytes": report["archive_bytes"], "complete_tree_sha256": report["complete_tree_sha256"],
        "registered_working_artifacts": artifacts, "registered_working_artifacts_sha256": artifact_sha,
        "original_router_collect_sha256": common.sha(operation / "ROUTER_COLLECT.json"),
        "provider_binding": {"provider": "kaggle", "account": "qiqian", "identity_verified": True,
            "remote_state": "COMPLETE", "remote_effect_unknown": False, **binding},
        "original_execute": execution, "original_retention_receipt": pin(root / "VERIFIED.json"),
        "original_operation_root": str(operation), "complete_retained_task_root": str(root),
        "original_scientific_result_sha256": task["scientific_result_sha256"],
        "read_only_transport_records": old_ledger.readonly_transport_records(operation),
        "retainer_source_sha256": RETAINER_SHA, "common_source_sha256": COMMON_SHA, "admitter_source_sha256": common.sha(__file__),
        "scope": "one_registered_original_key_and_its_retained_official_submit_history",
        "unrecorded_external_operations_certified_absent": False,
        "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0,
        "training_superiority_generalization_or_dynamic_control_benefit_claimed": False}
    if task["mode"] == "step":
        receipt.update(checkpoint_receipt_sha256=common.sha(root / "raw/scientific_result/UPDATE/COMPLETE_CHECKPOINT.pt.json"),
            checkpoint_file_sha256=science["after_checkpoint"]["file_sha256"],
            checkpoint_bytes=science["after_checkpoint"]["bytes"], completed_optimizer_updates=science["step"])
    return receipt, task, science, (c, a, protocol)


def complete_cohort(args, t, ledger, retainer):
    context = common.load_science(Path(args.study_root).resolve()); c, a, protocol = context
    rows = t.read_json(Path(args.task_map)); entries = rows["tasks"]
    expected_count = 18 if args.mode == "updates" else 8
    common.require(len(entries) == expected_count, "The complete registered cohort population is required")
    requests, kernels, keys, assembled, attempts = set(), set(), set(), [], []
    for entry in entries:
        recomputed, task, _, _ = task_admission(entry, t, ledger, retainer, context)
        admission_path = Path(entry["admission_path"]).resolve()
        old = c.read_pinned(admission_path, entry["admission_sha256"])
        # Original path-bearing evidence is kept at its actual original location.
        old_stable = {k: v for k, v in old.items() if k != "read_only_transport_records"}
        current_stable = {k: v for k, v in recomputed.items() if k != "read_only_transport_records"}
        common.require(old_stable == current_stable
            and all(row in recomputed["read_only_transport_records"] for row in old["read_only_transport_records"]),
            "Original per-task admission or its preserved transport history differs")
        common.require(task["mode"] == ("step" if args.mode == "updates" else "readout"), "Different logical phase was substituted")
        provider = recomputed["provider_binding"]
        common.require(provider["request_id"] not in requests and provider["kernel_id"] not in kernels
            and task["execution_key"] not in keys, "Repeated original key/provider request/kernel in complete cohort")
        requests.add(provider["request_id"]); kernels.add(provider["kernel_id"]); keys.add(task["execution_key"])
        assembled.append({"directory": str(Path(entry["retained_root"]).resolve() / "raw/scientific_result"),
            "task_sha256": recomputed["scientific_task_sha256"], "admission_path": str(admission_path),
            "admission_sha256": entry["admission_sha256"]})
        attempts.append({"execution_key": task["execution_key"], "admission": pin(admission_path),
                         "provider_binding": provider, "original_execute": recomputed["original_execute"],
                         "all_current_read_only_transport_records": recomputed["read_only_transport_records"]})
    output = Path(args.output).resolve(); output.mkdir(parents=True, exist_ok=False)
    t.save_json(output / "ORIGINAL_ATTEMPTED_LEDGER.json", {"schema": common.PROFILE + ".original-cohort-ledger",
        "phase": args.mode, "protocol_sha256": common.PROTOCOL, "source_manifest_sha256": common.SOURCE,
        "environment_sha256": common.ENVIRONMENT, "tasks": attempts, "original_scientific_attempts": len(attempts),
        "unresolved_failed_or_substituted_original_tasks": [], "official_original_cohort_admitted": True,
        "complete_scientific_cohort_collector_pending": True, "new_neural_calls": 0, "new_provider_calls": 0})
    if args.mode == "updates":
        result = a.collect_updates(assembled, protocol, common.PROTOCOL, output / "scientific_files")
        filename = "COHORT_READY.json"
    else:
        common.require(args.cohort_ready and args.cohort_ready_sha256, "All-eight readout collection requires original complete18 gate")
        result = a.collect_readouts(assembled, args.cohort_ready, args.cohort_ready_sha256, protocol, common.PROTOCOL,
                                   output / "scientific_files")
        filename = "DIAGNOSTIC_COMPLETE.json"
    t.save_json(output / "ADMITTED_COHORT.json", {"schema": common.PROFILE + ".original-cohort-admitted",
        "phase": args.mode, "protocol_sha256": common.PROTOCOL, "source_manifest_sha256": common.SOURCE,
        "original_attempted_ledger_sha256": common.sha(output / "ORIGINAL_ATTEMPTED_LEDGER.json"),
        "scientific_complete_receipt": pin(output / "scientific_files" / filename),
        "complete_official_and_scientific_population_admitted": True, "original_scientific_attempts": len(entries),
        "new_neural_calls": 0, "new_optimizer_updates": 0, "new_provider_calls": 0,
        "training_superiority_generalization_or_dynamic_control_benefit_claimed": False})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("task", "updates", "readouts"), required=True)
    for name in ("transport-primitives", "original-ledger-primitives", "retainer", "output"):
        parser.add_argument("--" + name, required=True)
    for name in ("operation-root", "retained-root", "verified-sha256", "study-root", "task-map", "cohort-ready", "cohort-ready-sha256"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    common.require(common.sha(common.__file__) == COMMON_SHA, "Operational common source differs from its reviewed final pin")
    t = common.load_module(args.transport_primitives, common.TRANSPORT, "diagnostic_original_transport")
    ledger = common.load_module(args.original_ledger_primitives, common.OLD_LEDGER, "diagnostic_original_execute_gate")
    retainer = common.load_module(args.retainer, RETAINER_SHA, "diagnostic_original_retainer")
    output = Path(args.output).resolve()
    try:
        if args.mode == "task":
            common.require(args.operation_root and args.retained_root and args.verified_sha256, "Task mode requires its original operation/retention")
            common.require(not output.exists(), "Admission must not overwrite any earlier original receipt")
            receipt, _, _, _ = task_admission(vars(args), t, ledger, retainer)
            output.mkdir(parents=True, exist_ok=False)
            retained = Path(args.retained_root).resolve()
            publish_admission(output, retained, receipt, t)
        else:
            common.require(args.study_root and args.task_map, "Cohort mode requires the sealed source and full task map")
            complete_cohort(args, t, ledger, retainer)
        common.require("torch" not in sys.modules, "Pure-file admission imported a neural runtime")
        print(json.dumps({"status": "admitted", "phase": args.mode, "output": str(output), "new_neural_calls": 0, "new_provider_calls": 0}, sort_keys=True))
    except BaseException as error:
        if not output.exists():
            output.mkdir(parents=True, exist_ok=False)
        rollback_error = None
        if args.mode == "task" and args.retained_root:
            try:
                withdraw_publication(output, Path(args.retained_root).resolve(), t)
            except BaseException as rollback:
                rollback_error = type(rollback).__name__ + ": " + str(rollback)
        t.save_json(output / "ADMISSION_FAILED.json", {"schema": common.PROFILE + ".original-admission-failed",
            "mode": args.mode, "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "publication_rollback_error": rollback_error,
            "new_neural_calls": 0, "new_optimizer_updates": 0, "new_provider_calls": 0,
            "original_scientific_attempt_was_not_reexecuted": True})
        raise


if __name__ == "__main__":
    main()
