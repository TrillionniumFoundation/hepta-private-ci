"""Admit the five original paired-global tasks using retained bytes only.

No provider operation, Torch import, generator call or retry is performed.
The immutable five-task operations plan, original submit event histories,
complete v2 retentions and sealed scientific collector remain separate gates.
Read/retention failures are preserved as transport audit, never substituted
for a successful or failed neural execution.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import traceback


OPERATIONS_SHA = "5f7f3d8d6ff870b9940bcd5ef2d5993324210338488483b3d8a69b13792bb96c"
RETAINER_SHA = "8a64e05f98ba9338271f31edff5caf336465a41672286c2a33af2315fe377ad5"
SCHEMA = "hepta.paired-global.original-five-task-ledger-admission.v1"


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_module(path, pin, name):
    require(sha(path) == pin, "Immutable pure-file verifier source differs")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    require("torch" not in sys.modules, "Pure-file admission imported Torch")
    return value


def file_pin(path):
    return {"path": str(Path(path).resolve()), "bytes": Path(path).stat().st_size, "sha256": sha(path)}


def readonly_transport_records(part):
    paths = set()
    for pattern in ("*_ERROR.json", "*_READ_ERROR_*.json", "COLLECT*_H_*.json", "ARTIFACTS*_H_*.json"):
        paths.update(part.glob(pattern))
    records = []
    for path in sorted(paths):
        try:
            value = json.loads(path.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError):
            value = None  # Original SSH read errors can be plain text; retain their exact bytes.
        code = value.get("error", {}).get("code") if isinstance(value, dict) and isinstance(value.get("error"), dict) else None
        kind = "readonly_transport_timeout" if code == "PROVIDER_OBSERVATION_TIMEOUT" else "original_readonly_transport_record"
        records.append({"kind": kind, **file_pin(path), "observed_error_code": code, "scientific_attempt": False})
    return records


def verify_original_execute(part, row, official, retainer):
    request = retainer.read_json(part / "ORIGINAL_EXECUTE_REQUEST.json")
    start = retainer.read_json(part / "EXECUTE_H_START.json")
    terminal = retainer.read_json(part / "EXECUTE_H_STATUS.json")
    job = start["job"]
    require(start["audit_recorded"] is True and start["launch"]["ok"] is True
            and job["args"] == request["args"] == ["execute", "--request-id", row["execution_key"]]
            and job["executable"] == request["executable"]
            and job["idempotency_key"] == request["idempotency_key"] == row["execution_key"] + "-execute"
            and job["launch_state"] == "launched" and job["launch_error"] is None,
            "Original owner execute claim differs or did not launch")
    require(terminal["job_id"] == job["id"] and terminal["state"] == "succeeded" and terminal["exit_code"] == 0
            and terminal["timed_out"] is False and terminal["cancelled"] is False
            and terminal["automatic_retry"] is False and terminal["output_complete"] is True
            and terminal["output_durable"] is True and terminal["terminal_publication_confirmed"] is True
            and all(v is False for v in terminal["log_truncated"].values())
            and all(v is True for v in terminal["log_synced"].values())
            and all(v is None for v in terminal["log_errors"].values()),
            "Original execute terminal observation is failed, incomplete or unresolved")
    require(terminal["log_bytes"]["stdout"]["stored"] == terminal["log_bytes"]["stdout"]["seen"]
            == (part / "ROUTER_ACK.json").stat().st_size, "Original complete ACK stdout length differs")
    starts = [retainer.read_json(path)["job"] for path in part.glob("EXECUTE_H_START*.json")]
    require(starts and {item["id"] for item in starts} == {job["id"]}
            and all(item["args"] == job["args"] for item in starts), "More than one original execute job was retained")
    events = official["events"]
    require(sum(event["event"] == "execution_claimed" for event in events) == 1
            and sum(event["event"] == "effect_intent_persisted" and event.get("stage") == "submit" for event in events) == 1
            and sum(event["event"] == "effect_response_received" and event.get("stage") == "submit" for event in events) == 1
            and set(official["effects"]) == {"submit"} and official["effects"]["submit"]["status"] == "confirmed",
            "Submit event population is repeated, failed or lacks one durable response")
    submitted, observed = official["receipts"]["submit"], official["receipts"]["observation"]
    require(submitted["submission_state"] == "ACCEPTED" and submitted["remote_submission_state"] == "ACKNOWLEDGED"
            and submitted["remote_effect_unknown"] is False
            and all(submitted[key] == observed[key] for key in
                    ("request_id", "kernel_id", "notebook_ref", "notebook_version", "input_digest")),
            "Original submit response differs from the eventual fixed provider identity")
    return {"original_h_execute_job_id": job["id"], "original_execute_request": file_pin(part / "ORIGINAL_EXECUTE_REQUEST.json"),
        "original_execute_start": file_pin(part / "EXECUTE_H_START.json"),
        "original_execute_terminal": file_pin(part / "EXECUTE_H_STATUS.json"),
        "execution_claims": 1, "submit_effect_intents": 1, "submit_effect_responses": 1,
        "initial_acknowledged_submit_unobserved_remote_state_is_not_unresolved_submission": True}


def verify_retention(root, verified_pin, official, binding, retainer):
    root = Path(root).resolve(); verified_path = retainer.regular(root, "VERIFIED.json")
    require(sha(verified_path) == verified_pin, "Original v2 retention receipt changed")
    report = retainer.read_json(verified_path)
    require(report["schema"] == retainer.SCHEMA and report["retainer_source_sha256"] == RETAINER_SHA
            and report["status"] == "original_complete_retained" and report["binding"] == binding
            and report["complete_retention_verified"] is True and report["scientific_files_qualified"] is True
            and report["all_raw_bytes_and_exact_set_verified"] is True
            and report["recorded_resource_gates_verified"] is True
            and report["provider_original_single_task_binding_verified"] is True
            and report["complete_cache_exact_set_verified"] is True
            and report["all_original_provider_outputs_and_logs_verified"] is True,
            "Task lacks complete original byte retention, scientific-file or resource qualification")
    provider_rows, controller_rows = report["provider_files"], report["controller_cache_metadata"]
    declared_provider = {"artifacts/" + r["name"]: {"bytes": r["bytes"], "sha256": r["sha256"]}
                         for r in official["outputs"]["files"]}
    declared_provider.update({"logs/" + name + ".log": {"bytes": r["bytes"], "sha256": r["sha256"]}
                              for name, r in official["outputs"]["logs"].items()})
    require({r["path"]: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in provider_rows} == declared_provider
            and len(provider_rows) == len(declared_provider) == report["actual_provider_export_files"] <= 32
            and sum(r["bytes"] for r in provider_rows) == report["actual_provider_export_bytes"] <= 128 * 2**20,
            "Whole actual provider export population or budget changed")
    metadata, metadata_binding = retainer.cache_metadata(root, official)
    require(controller_rows == metadata and report["controller_cache_binding"] == metadata_binding
            and len(controller_rows) == report["actual_controller_metadata_files"] == 2
            and sum(r["bytes"] for r in controller_rows) == report["actual_controller_metadata_bytes"],
            "Full controller cache metadata changed or was charged as a provider output")
    for row in [*provider_rows, *controller_rows]:
        path = retainer.regular(root, row["path"])
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "Retained original output bytes changed")
    raw = root / "raw"; index_path = retainer.regular(raw, "COMPLETE_TREE.json")
    require(sha(index_path) == report["complete_tree_sha256"], "Complete raw index changed")
    index = retainer.read_json(index_path); rows = {row["path"]: row for row in index["files"]}
    require(index["index_excludes_only_itself"] is True and index["failure_prefix_files_filtered"] is False
            and len(rows) == len(index["files"]), "Raw index was filtered or repeated")
    expected_raw = set(rows) | {"COMPLETE_TREE.json"}
    require({p.relative_to(raw).as_posix() for p in raw.rglob("*") if p.is_file()} == expected_raw
            and len(expected_raw) == report["raw_regular_files"], "Retained raw file population changed")
    for name, row in rows.items():
        path = retainer.regular(raw, name)
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "A retained raw original file changed")
    require(sum(r["bytes"] for r in rows.values()) + index_path.stat().st_size == report["raw_bytes_including_index"],
            "Full retained raw byte count changed")
    archive = retainer.regular(root, "COMPLETE_ORIGINAL.tar.gz")
    require(archive.stat().st_size == report["archive_bytes"] and sha(archive) == report["archive_sha256"],
            "Original complete archive is missing or changed")
    originals = report["original_receipts"]
    for name, row in originals.items():
        path = retainer.regular(root, name)
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "Original admission input changed")
    expected = {"VERIFIED.json", "COMPLETE_ORIGINAL.tar.gz", *originals,
                *[r["path"] for r in provider_rows + controller_rows], *["raw/" + name for name in expected_raw]}
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    require(actual == expected and not any(p.is_symlink() for p in root.rglob("*"))
            and sum((root / name).stat().st_size for name in actual) <= 2 * 2**30,
            "Whole retained tree gained, lost or changed a resource-accounted file")
    result = retainer.read_json(root / "artifacts/PAIRED_RESULT.json")
    resources = retainer.read_json(raw / "RESOURCE_ADMISSION.json")
    require(result["scientific_exit_succeeded"] is True and result["scientific_returncode"] == 0
            and result["scientific_timeout"] is False and result["scientific_process_started"] is True
            and 0 <= result["scientific_wall_seconds"] <= 480 and 0 <= result["outer_wall_seconds_before_result"] <= 600
            and set(resources["free_disk_bytes"]) == {"raw_filesystem", "working_filesystem"}
            and all(n >= 8 * 2**30 for n in resources["free_disk_bytes"].values()),
            "Original science exit or measured resource gate failed")
    return report


def collect(args):
    output = Path(args.output).resolve(); output.mkdir(parents=True, exist_ok=False)
    retainer = load_module(Path(args.retainer), RETAINER_SHA, "immutable_paired_retainer_v2")
    retainer.sync_dir(output.parent); retainer.sync_dir(output)
    try:
        operations_root = Path(args.operations_root).resolve()
        require(sha(operations_root / "OPERATIONS.json") == OPERATIONS_SHA, "The original five-task operations plan changed")
        operations = retainer.read_json(operations_root / "OPERATIONS.json")
        mapping = retainer.read_json(args.retained_map)
        require(set(mapping) == {f"part-{i}" for i in range(5)}
                and {p.name for p in operations_root.glob("part-*") if p.is_dir()} == set(mapping)
                and len(operations["tasks"]) == 5, "Missing or additional declared original scientific task")
        require(operations["protocol_sha256"] == retainer.PROTOCOL_SHA
                and operations["source_manifest_sha256"] == retainer.SOURCE_SHA
                and operations["archive_sha256"] == retainer.STUDY_SHA, "Wrong original scientific study")
        ledger, scientific, transport = [], [], []
        for i, row in enumerate(operations["tasks"]):
            name, part = f"part-{i}", operations_root / f"part-{i}"
            require(row["part"] == i and row["execution_key"] == f"ndu-proper-pair-88bf-{retainer.PROTOCOL_SHA[:12]}-part-{i}",
                    "Original five logical identities changed")
            source = part / "source.py"
            require(sha(source) == row["source_sha256"] and source.stat().st_size == row["source_bytes"], "Original source changed")
            for filename, field in (("ORIGINAL_PLAN_REQUEST.json", "plan_request_sha256"),
                ("ORIGINAL_EXECUTE_REQUEST.json", "execute_request_sha256"),
                ("FIRST_READONLY_COLLECT_REQUEST.json", "first_readonly_collect_request_sha256")):
                require(sha(part / filename) == row[field], "Original immutable provider request changed")
            config = retainer.source_configuration(source)
            packets = [retainer.read_json(part / n) for n in ("ROUTER_PLAN.json", "ROUTER_ACK.json", "ROUTER_COLLECT.json")]
            official, binding = retainer.official_binding(*packets, config, sha(source))
            require(official["outcome"]["compute_succeeded"] is True
                    and official["receipts"]["observation"]["remote_state"] == "COMPLETE",
                    "Original scientific task remains failed or unresolved")
            execute = verify_original_execute(part, row, official, retainer)
            retained = Path(mapping[name]["directory"]).resolve()
            require(not output.is_relative_to(retained), "Collection output would modify an admitted original input")
            verified = verify_retention(retained, mapping[name]["verified_sha256"], official, binding, retainer)
            for old, current in (("ORIGINAL_PLAN.json", "ROUTER_PLAN.json"), ("ORIGINAL_ACK.json", "ROUTER_ACK.json"),
                                 ("ORIGINAL_COLLECT.json", "ROUTER_COLLECT.json"), ("ORIGINAL_SUBMITTED_SOURCE.py", "source.py")):
                require(sha(retained / old) == sha(part / current), "Operations ledger and retained original input differ")
            require(verified["logical_task_id"] == row["logical_task_id"], "Scientific file gate belongs to another logical task")
            task_dir = retained / "raw/scientific_result"
            scientific.append({"directory": str(task_dir), "task_sha256": verified["task_sha256"]})
            ledger.append({"part": i, "execution_key": row["execution_key"], "logical_task_id": row["logical_task_id"],
                "binding": binding, "original_router_receipts": {n: file_pin(part / n) for n in
                    ("ROUTER_PLAN.json", "ROUTER_ACK.json", "ROUTER_COLLECT.json")}, "original_execute": execute,
                "retained_directory": str(retained), "verified": file_pin(retained / "VERIFIED.json"),
                "counts": verified["counts"], "actual_provider_export_bytes": verified["actual_provider_export_bytes"],
                "actual_provider_export_files": verified["actual_provider_export_files"],
                "controller_metadata_bytes": verified["actual_controller_metadata_bytes"],
                "archive_sha256": verified["archive_sha256"], "complete_tree_sha256": verified["complete_tree_sha256"],
                "all_original_bytes_rechecked": True})
            for path in sorted(part.rglob("RETENTION_FAILED.json")):
                failure = retainer.read_json(path)
                require(failure["new_provider_calls"] == failure["new_neural_calls"] == failure["new_optimizer_updates"] == 0,
                        "A purported transport-only failure contains scientific execution")
                transport.append({"kind": "original_retention_failure_preserved", **file_pin(path), "scientific_attempt": False})
            transport.extend(readonly_transport_records(part))
        for key in ("kernel_id", "request_id", "notebook_ref"):
            require(len({row["binding"][key] for row in ledger}) == 5, "Distinct tasks reused a provider execution")
        ledger_receipt = {"schema": SCHEMA + ".attempted-ledger", "status": "five_original_provider_tasks_admitted",
            "operations_sha256": OPERATIONS_SHA, "protocol_sha256": retainer.PROTOCOL_SHA,
            "source_manifest_sha256": retainer.SOURCE_SHA, "environment_sha256": retainer.ENVIRONMENT_SHA,
            "tasks": ledger, "transport_audit": transport, "original_scientific_attempts": 5,
            "unresolved_or_failed_scientific_tasks": [], "substituted_or_retried_scientific_tasks": [],
            "scope": "five_predeclared_logical_keys_and_their_retained_original_submit_event_histories",
            "unrecorded_external_operations_certified_absent": False, "all_original_provider_tasks_complete_and_retained": True,
            "overall_execution_qualification": False, "new_provider_calls": 0, "new_neural_calls": 0}
        retainer.save_json(output / "OFFICIAL_ATTEMPTED_LEDGER.json", ledger_receipt)
        first = Path(mapping["part-0"]["directory"]).resolve()
        config = retainer.source_configuration(first / "ORIGINAL_SUBMITTED_SOURCE.py")
        study = first / "raw/inputs" / config["study_archive_root"]
        runner = load_module(study / config["runner_path"], retainer.RUNNER_SHA, "sealed_paired_five_part_collector")
        protocol = runner.read_protocol(study / config["protocol_path"], retainer.PROTOCOL_SHA)
        runner.verify_source(study / config["source_manifest_path"], protocol)
        science = runner.collect_profile(study / config["protocol_path"], retainer.PROTOCOL_SHA,
                                         "kaggle-qiqian", scientific, output / "scientific_files")
        require(science["counts"] == runner.TOTAL_COUNTS and science["optimizer_updates"] == 0
                and "torch" not in sys.modules, "Complete sealed scientific profile collection differs")
        report = {"schema": SCHEMA + ".qualified", "status": "qualified_five_part_original_profile",
            "source_manifest_sha256": retainer.SOURCE_SHA, "protocol_sha256": retainer.PROTOCOL_SHA,
            "environment_sha256": retainer.ENVIRONMENT_SHA, "operations_sha256": OPERATIONS_SHA,
            "official_attempted_ledger_sha256": sha(output / "OFFICIAL_ATTEMPTED_LEDGER.json"),
            "scientific_five_part_sha256": sha(output / "scientific_files/SCIENTIFIC_FILES_QUALIFIED.json"),
            "counts": science["counts"], "original_scientific_attempts": 5, "optimizer_updates": 0,
            "overall_execution_qualification": True, "all_original_bytes_and_resource_gates_verified": True,
            "transport_errors_preserved_without_science_reexecution": True,
            "training_or_dynamic_controller_benefit_claimed": False, "collector_source_sha256": sha(__file__),
            "retainer_source_sha256": RETAINER_SHA, "sealed_scientific_collector_sha256": retainer.RUNNER_SHA,
            "new_provider_calls": 0, "new_neural_calls": 0, "Torch_imports": 0, "new_optimizer_updates": 0}
        retainer.save_json(output / "QUALIFIED.json", report)
        print(json.dumps(report, sort_keys=True))
        return report
    except BaseException as error:
        retainer.save_json(output / "COLLECTION_FAILED.json", {"schema": SCHEMA, "status": "not_admitted",
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "overall_execution_qualification": False, "original_inputs_not_modified": True,
            "new_provider_calls": 0, "new_neural_calls": 0, "new_optimizer_updates": 0})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("operations-root", "retained-map", "retainer", "output"):
        parser.add_argument("--" + argument, required=True)
    collect(parser.parse_args())
