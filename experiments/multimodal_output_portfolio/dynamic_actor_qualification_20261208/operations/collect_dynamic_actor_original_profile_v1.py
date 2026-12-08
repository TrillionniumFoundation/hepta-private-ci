"""Admit all four original actor tasks using complete retained bytes only.

This script performs no provider, Torch or neural call. It checks each original
execute event history separately from scientific files and keeps read errors
and retention failures as transport evidence, without replacing any task.
"""
import argparse
import json
from pathlib import Path
import sys
import traceback

import dynamic_actor_retention_common_v1 as common


SCHEMA = "hepta.dynamic-actor.original-four-task-ledger-admission.v1"
COMMON_SHA = "f00e734bf5c0dfb161fb757525a07844da98d2c74549c67b8c0aeaf5648cfe80"
RETAINER_SHA = "a24cd456ec2580d36b7e218d395e5842291ac8cedcff66fef4a13a51542c38b8"


def verify_retention(root, verified_sha, official, binding, config, retainer, transport):
    root = Path(root).resolve(); path = transport.regular(root, "VERIFIED.json")
    common.require(common.sha(path) == verified_sha, "Original retention receipt changed")
    report = transport.read_json(path)
    common.require(report["schema"] == retainer.SCHEMA and report["retainer_source_sha256"] == RETAINER_SHA
        and report["common_source_sha256"] == COMMON_SHA and report["binding"] == binding
        and report["status"] == "original_complete_retained" and report["complete_retention_verified"] is True
        and report["scientific_files_qualified"] is True and report["all_raw_bytes_and_exact_set_verified"] is True
        and report["recorded_resource_gates_verified"] is True and report["complete_cache_exact_set_verified"] is True
        and report["all_original_provider_outputs_and_logs_verified"] is True
        and report["provider_original_single_task_binding_verified"] is True,
        "Missing original complete byte, science, resource or provider binding gate")
    provider = {"artifacts/" + row["name"]: {"bytes": row["bytes"], "sha256": row["sha256"]}
                for row in official["outputs"]["files"]}
    provider.update({"logs/" + name + ".log": {"bytes": row["bytes"], "sha256": row["sha256"]}
                     for name, row in official["outputs"]["logs"].items()})
    reported = {row["path"]: {"bytes": row["bytes"], "sha256": row["sha256"]} for row in report["provider_files"]}
    common.require(reported == provider and len(reported) == len(report["provider_files"])
        == report["actual_provider_export_files"] <= common.EXPORT_FILES
        and sum(row["bytes"] for row in provider.values()) == report["actual_provider_export_bytes"] <= common.EXPORT_BYTES,
        "Actual full provider population/bytes differ or exceed declared gate")
    metadata, metadata_binding = transport.cache_metadata(root, official)
    common.require(metadata == report["controller_cache_metadata"] and metadata_binding == report["controller_cache_binding"],
                   "Controller cache originals changed")
    for name, row in provider.items():
        member = transport.regular(root, name)
        common.require(member.stat().st_size == row["bytes"] and common.sha(member) == row["sha256"], "Provider bytes changed")
    archive = transport.regular(root, "COMPLETE_ORIGINAL.tar.gz")
    common.require(archive.stat().st_size == report["archive_bytes"] and common.sha(archive) == report["archive_sha256"],
                   "Original complete archive changed")
    raw = root / "raw"; index_path = transport.regular(raw, "COMPLETE_TREE.json")
    common.require(common.sha(index_path) == report["complete_tree_sha256"], "Original complete index changed")
    index = transport.read_json(index_path); raw_rows = common.complete_inventory(raw, transport)
    common.require(index["schema"] == "hepta.complete-tree-index.v1" and index["index_excludes_only_itself"] is True
        and index["failure_prefix_files_filtered"] is False
        and [row for row in raw_rows if row["path"] != "COMPLETE_TREE.json"] == sorted(index["files"], key=lambda row: row["path"])
        and len(raw_rows) == report["raw_regular_files"]
        and sum(row["bytes"] for row in raw_rows) == report["raw_bytes_including_index"], "Complete raw set/bytes changed")
    expected = set(provider) | {row["path"] for row in metadata} | {"COMPLETE_ORIGINAL.tar.gz", "VERIFIED.json"}
    expected.update(report["original_receipts"])
    expected.update("raw/" + row["path"] for row in raw_rows)
    actual = common.complete_inventory(root, transport)
    common.require({row["path"] for row in actual} == expected
                   and sum(row["bytes"] for row in actual) <= common.STORAGE_BYTES, "Retained set changed or exceeds storage gate")
    result = transport.read_json(root / "artifacts/PAIRED_RESULT.json")
    resources = retainer.resource_admission(raw, root / "artifacts", official, result, report, config, transport)
    common.require(resources["recorded_resource_gates_verified"] is True, "Recorded complete resources no longer match")
    science = common.scientific_admission(raw, config, result, transport)
    common.require(science["scientific_files_qualified"] is True and science["task_sha256"] == report["task_sha256"],
                   "Original sealed scientific gate no longer matches")
    return report, science


def collect(args):
    common.require(common.sha(common.__file__) == COMMON_SHA, "Reviewed common source changed")
    transport = common.load_module(args.transport_primitives, common.TRANSPORT, "actor_transport16_primitives")
    ledger = common.load_module(args.ledger_primitives, common.LEDGER, "actor_old_original_ledger_primitives")
    retainer = common.load_module(args.retainer, RETAINER_SHA, "actor_original_retainer")
    operations_path = Path(args.operations).resolve()
    common.require(common.sha(operations_path) == args.operations_sha256, "Original operations seal changed")
    operations = transport.read_json(operations_path)
    common.require(operations["schema"] == common.PROFILE + ".operations"
        and operations["protocol_sha256"] == common.PROTOCOL and operations["source_manifest_sha256"] == common.SOURCE
        and operations["execution_plan_sha256"] == common.PLAN
        and operations["template_sha256"] == common.TEMPLATE and len(operations["tasks"]) == 4,
        "Different declared original four-task operations")
    task_map = transport.read_json(args.task_map)
    common.require(type(task_map) is dict and set(task_map) == {"tasks"} and len(task_map["tasks"]) == 4,
                   "Exactly four original retained tasks required")
    root = Path(args.output).resolve()
    common.require(not root.is_relative_to(operations_path.parent)
        and all(not root.is_relative_to(Path(row["retained_root"]).resolve()) for row in task_map["tasks"]),
        "Collection must not alter any original input")
    root.mkdir(parents=True, exist_ok=False); transport.sync_dir(root.parent)
    records, tasks, audits = [], [], []
    try:
        mapping = {row["execution_key"]: row for row in task_map["tasks"]}
        common.require(len(mapping) == 4 and set(mapping) == {row["execution_key"] for row in operations["tasks"]},
                       "Repeated, missing or substituted task in retained map")
        for row in operations["tasks"]:
            part = operations_path.parent / transport.safe_name(row["relative_directory"])
            source = transport.regular(part, "source.py")
            common.require(common.sha(source) == row["source_sha256"], "Original submitted source changed")
            config = common.source_configuration(source)
            common.require(config["execution_key"] == row["execution_key"] and config["logical_task_id"] == row["logical_task_id"],
                           "Operations row and original source disagree")
            plan, ack, collected = [transport.read_json(transport.regular(part, name))
                                    for name in ("ROUTER_PLAN.json", "ROUTER_ACK.json", "ROUTER_COLLECT.json")]
            official, binding = common.official_binding(plan, ack, collected, config, common.sha(source), transport)
            original_execute = ledger.verify_original_execute(part, row, official, transport)
            retained = Path(mapping[row["execution_key"]]["retained_root"]).resolve()
            for name, original in (("ORIGINAL_PLAN.json", "ROUTER_PLAN.json"), ("ORIGINAL_ACK.json", "ROUTER_ACK.json"),
                                   ("ORIGINAL_COLLECT.json", "ROUTER_COLLECT.json"), ("ORIGINAL_SUBMITTED_SOURCE.py", "source.py")):
                common.require(common.sha(transport.regular(retained, name)) == common.sha(transport.regular(part, original)),
                               "Retained original receipt/source and official operation differ")
            report, science = verify_retention(retained, mapping[row["execution_key"]]["verified_sha256"],
                official, binding, config, retainer, transport)
            common.require(official["outcome"]["compute_succeeded"] is True
                           and official["receipts"]["observation"]["remote_state"] == "COMPLETE", "Original provider did not complete")
            records.append({**row, "provider_binding": binding, "original_execute": original_execute,
                "retained_root": str(retained), "verified_sha256": mapping[row["execution_key"]]["verified_sha256"],
                "task_sha256": science["task_sha256"], "counts": science["counts"],
                "actual_provider_export_bytes": report["actual_provider_export_bytes"],
                "actual_provider_export_files": report["actual_provider_export_files"]})
            tasks.append({"directory": str(retained / "raw/scientific_result"), "task_sha256": science["task_sha256"]})
            audits.extend(ledger.readonly_transport_records(part))
        common.require(len({row["provider_binding"]["kernel_id"] for row in records}) == 4
            and len({row["provider_binding"]["request_id"] for row in records}) == 4
            and len({row["provider_binding"]["notebook_ref"] for row in records}) == 4, "Original provider identities repeat")
        for path in operations_path.parent.rglob("RETENTION_FAILED.json"):
            audits.append({"kind": "original_readonly_retention_failure_preserved", **ledger.file_pin(path), "scientific_attempt": False})
        attempted = {"schema": SCHEMA + ".attempted-ledger", "status": "four_original_tasks_admitted",
            "operations_sha256": args.operations_sha256, "protocol_sha256": common.PROTOCOL,
            "source_manifest_sha256": common.SOURCE, "environment_sha256": common.ENVIRONMENT,
            "scope": "four_predeclared_keys_and_complete_original_retained_submit_event_histories",
            "original_scientific_attempts": 4, "records": records, "transport_audit": audits,
            "substituted_or_retried_scientific_tasks": [], "unresolved_or_failed_scientific_tasks": [],
            "unrecorded_external_operations_certified_absent": False, "overall_execution_qualification": False,
            "new_neural_calls": 0, "new_provider_calls": 0}
        transport.save_json(root / "OFFICIAL_ATTEMPTED_LEDGER.json", attempted)
        study = Path(records[0]["retained_root"]) / "raw/inputs/dynamic-actor-qualification-v1"
        contract, _, _ = common.load_science(study)
        scientific = contract.collect_profile(study / "DYNAMIC_ACTOR_PROTOCOL_V1.json", common.PROTOCOL, tasks, root / "scientific_files")
        common.require("torch" not in sys.modules, "Whole-file collector imported Torch")
        result = {"schema": SCHEMA + ".qualified", "status": "qualified_four_original_tasks",
            "operations_sha256": args.operations_sha256, "protocol_sha256": common.PROTOCOL,
            "source_manifest_sha256": common.SOURCE, "environment_sha256": common.ENVIRONMENT,
            "official_attempted_ledger_sha256": common.sha(root / "OFFICIAL_ATTEMPTED_LEDGER.json"),
            "scientific_files_sha256": common.sha(root / "scientific_files/SCIENTIFIC_FILES_QUALIFIED.json"),
            "original_scientific_attempts": 4, "counts": scientific["counts"],
            "completed_root_queries": scientific["completed_root_queries"], "optimizer_updates": 0,
            "all_original_bytes_and_resource_gates_verified": True, "overall_execution_qualification": True,
            "native_variance_or_training_benefit_claimed": False, "new_neural_calls": 0, "new_provider_calls": 0,
            "collector_source_sha256": common.sha(__file__), "retainer_source_sha256": RETAINER_SHA}
        transport.save_json(root / "QUALIFIED.json", result)
        print(json.dumps(result, sort_keys=True))
        return result
    except BaseException as error:
        transport.save_json(root / "COLLECTION_FAILED.json", {"schema": SCHEMA, "status": "not_admitted",
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "already_verified_original_records": records, "overall_execution_qualification": False,
            "original_tasks_replayed": False, "new_neural_calls": 0, "new_provider_calls": 0})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("operations", "operations-sha256", "task-map", "transport-primitives", "ledger-primitives", "retainer", "output"):
        parser.add_argument("--" + name, required=True)
    collect(parser.parse_args())
