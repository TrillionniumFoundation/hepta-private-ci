"""Pure-file 16-update gate and all-22 scientific collection; never runs a model."""
import argparse
import json
from pathlib import Path
import traceback

import actor_training_admission_v1 as a
import actor_training_contract_v1 as c


def admitted_record(row, planned, protocol, protocol_sha256):
    root = Path(row["retained_root"]).resolve()
    admitted = a.read_pinned(a.regular(root, "ADMITTED_TASK.json"), row["admitted_task_sha256"])
    c.require(admitted["schema"] == c.PROFILE + ".original-task-admitted"
              and admitted["status"] == "complete_original_task_admitted"
              and admitted["official_original_task_admitted"] is True
              and admitted["complete_retention_verified"] is True and admitted["scientific_files_qualified"] is True
              and admitted["protocol_sha256"] == protocol_sha256
              and admitted["source_manifest_sha256"] == protocol["source_manifest_sha256"]
              and admitted["environment_sha256"] == c.ENVIRONMENT_SHA
              and admitted["original_scientific_attempts"] == 1 and admitted["unresolved_or_failed_original_attempts"] == []
              and all(admitted[key] == value for key, value in planned.items()),
              "Missing original complete-retention/scientific/provider admission")
    provider = admitted["provider_binding"]
    c.require(provider["provider"] == "kaggle" and provider["account"] == "qiqian"
              and provider["identity_verified"] is True and provider["remote_effect_unknown"] is False
              and provider["remote_state"] == "COMPLETE" and provider["notebook_version"] == 1
              and provider["router_request_id"] == planned["execution_key"]
              and type(provider["kernel_id"]) is int and type(provider["request_id"]) is str,
              "Different, unknown or unbound original provider task")
    task_root = root / "raw/scientific_result"
    task, result = a.verify_task(task_root, admitted["scientific_task_sha256"], protocol, protocol_sha256)
    c.require(admitted["counts"] == task["counts"], "Admission count differs from complete scientific files")
    return {"planned": planned, "retained_root": str(root), "admitted_task_sha256": row["admitted_task_sha256"],
            "admitted": admitted, "task": task, "result": result}


def make_cohort(records, protocol, protocol_sha256):
    c.require(len(records) == 16 and all(row["planned"]["mode"] == "update" for row in records), "Exactly sixteen updates required")
    chains, rows = {}, []
    for record in records:
        planned, step = record["planned"], record["result"]
        key = (planned["ancestor"], planned["arm"])
        chain = chains.setdefault(key, [])
        c.require(planned["step"] == len(chain)+1, "Missing, reordered or duplicated update")
        if chain:
            previous = chain[-1]
            c.require(step["before_checkpoint"] == previous["result"]["after_checkpoint"],
                      "A cold continuation changed the exact checkpoint identity")
            predecessor = step["after_checkpoint"]["parent"]["admitted_predecessor"]
            c.require(predecessor["admitted_task_sha256"] == previous["admitted_task_sha256"]
                      and predecessor["scientific_task_sha256"] == previous["admitted"]["scientific_task_sha256"]
                      and predecessor["execution_key"] == previous["planned"]["execution_key"],
                      "Cold continuation did not consume the unique admitted original predecessor")
        else:
            c.require(step["after_checkpoint"]["parent"]["admitted_predecessor"] is None, "First update acquired a predecessor")
        chain.append(record)
        rows.append({**planned, "original_task_sha256": record["admitted"]["scientific_task_sha256"],
            "admitted_task_sha256": record["admitted_task_sha256"],
            "checkpoint_file_sha256": step["after_checkpoint"]["file_sha256"],
            "checkpoint_payload_sha256": step["after_checkpoint"]["payload_sha256"]})
    c.require(set(chains) == {(ancestor, arm) for ancestor in c.ANCESTORS for arm in c.ARMS}
              and all(len(chain) == c.STEPS for chain in chains.values()), "Incomplete four-chain population")
    initial, inputs = {}, []
    for ancestor in c.ANCESTORS:
        initial[ancestor] = {arm: chains[ancestor, arm][0]["result"]["initial_numerical_sha256"] for arm in c.ARMS}
        c.require(len(set(initial[ancestor].values())) == 1, "Actual initial model/empty-SGD states differ between arms")
        c.require(len({chains[ancestor, arm][0]["result"]["frozen_parameters_and_buffers_sha256"] for arm in c.ARMS}) == 1,
                  "Frozen encoder/generator/first-layer/buffers differ between arms")
        for state in ("initial", *c.ARMS):
            arm = c.ARMS[0] if state == "initial" else state
            original = chains[ancestor, arm][0 if state == "initial" else -1]
            receipt = original["result"]["before_checkpoint" if state == "initial" else "after_checkpoint"]
            inputs.append({"ancestor": ancestor, "state": state, "binding_arm": arm,
                "completed_updates": 0 if state == "initial" else c.STEPS,
                **{key: receipt[key] for key in ("file_sha256", "payload_sha256", "numerical_state_sha256", "initial_numerical_sha256")},
                "source_execution_key": original["planned"]["execution_key"],
                "source_admitted_task_sha256": original["admitted_task_sha256"],
                "source_scientific_task_sha256": original["admitted"]["scientific_task_sha256"]})
    gate = {"schema": c.PROFILE + ".cohort-ready", "status": "all_original_updates_admitted",
        "protocol_sha256": protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
        "environment_sha256": c.ENVIRONMENT_SHA, "completed_optimizer_updates": 16,
        "all_original_official_attempted_ledger_and_full_bytes_admitted": True,
        "basis": "complete_source-file-reverification_and_the_exact_sixteen_original_operational_admission_receipts",
        "update_tasks": rows, "cross_arm_initial_numerical_identities": initial, "readout_inputs": inputs,
        "new_model_calls": 0, "new_data_constructor_calls": 0, "new_provider_calls": 0}
    c.validate_cohort_gate(gate, protocol_sha256, protocol["source_manifest_sha256"])
    return gate


def collect(args):
    root = Path(args.output).resolve(); root.mkdir(parents=True, exist_ok=False); c.fsync_directory(root.parent)
    records = []
    try:
        protocol = a.read_protocol(args.protocol, args.protocol_sha256)
        a.verify_source(args.source_manifest, protocol)
        expected = c.task_rows(args.protocol_sha256)
        if args.mode == "updates":
            expected = [row for row in expected if row["mode"] == "update"]
        mapping = json.loads(Path(args.task_map).read_bytes())
        c.require(mapping["protocol_sha256"] == args.protocol_sha256
                  and [row["execution_key"] for row in mapping["tasks"]] == [row["execution_key"] for row in expected],
                  "Collector map does not contain the entire original ordered population")
        for row, planned in zip(mapping["tasks"], expected, strict=True):
            records.append(admitted_record(row, planned, protocol, args.protocol_sha256))
        identities = [(row["admitted"]["provider_binding"]["provider"], row["admitted"]["provider_binding"]["account"],
                       row["admitted"]["provider_binding"]["kernel_id"], row["admitted"]["provider_binding"]["notebook_version"])
                      for row in records]
        c.require(len(set(identities)) == len(records), "One provider attempt was reused as two original logical tasks")
        gate = make_cohort(records[:16], protocol, args.protocol_sha256)
        if args.mode == "updates":
            c.write_json(root / "COHORT_READY.json", gate)
            result = {"schema": c.PROFILE + ".updates-collected", "status": "all_original_updates_admitted_validation_may_open",
                "cohort_gate_sha256": c.sha(root / "COHORT_READY.json"), "optimizer_updates": 16,
                "validation_opened_by_this_collector": False, "new_model_calls": 0, "new_provider_calls": 0}
        else:
            c.require(args.cohort_ready is not None and args.cohort_ready_sha256 is not None, "Original pre-readout cohort receipt required")
            original = a.read_pinned(args.cohort_ready, args.cohort_ready_sha256)
            c.require(original == gate, "Original full update cohort changed after validation opened")
            readouts = records[16:]
            c.require(len(readouts) == 6 and all(row["result"]["cohort_gate_sha256"] == args.cohort_ready_sha256 for row in readouts),
                      "Readouts did not share the fixed completed update cohort")
            totals = {name: sum(row["task"]["counts"][name] for row in records) for name in records[0]["task"]["counts"]}
            result = {"schema": c.PROFILE + ".scientific-chains-collected",
                "status": "all_22_scientific_tasks_and_admitted_receipts_verified_pending_final_operations_ledger",
                "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
                "environment_sha256": c.ENVIRONMENT_SHA, "cohort_gate_sha256": args.cohort_ready_sha256,
                "counts": totals, "optimizer_updates": 16, "readout_tasks": 6,
                "readouts": [{"ancestor": row["planned"]["ancestor"], "state": row["planned"]["state"],
                    "raw_X": row["result"]["raw_X"], "q_sample_mean": row["result"]["q_sample_mean"],
                    "raw_proper_scores": row["result"]["raw_proper_scores"], "counts": row["task"]["counts"],
                    "scientific_task_sha256": row["admitted"]["scientific_task_sha256"]} for row in readouts],
                "all_original_records": [{"execution_key": row["planned"]["execution_key"],
                    "retained_root": row["retained_root"], "admitted_task_sha256": row["admitted_task_sha256"],
                    "scientific_task_sha256": row["admitted"]["scientific_task_sha256"]} for row in records],
                "overall_execution_qualification": False, "complete_final_operational_attempt_ledger_verified_here": False,
                "training_superiority_or_variance_dominance_or_generalization_claimed": False,
                "new_model_calls": 0, "new_data_constructor_calls": 0, "new_provider_calls": 0}
        c.write_json(root / "COLLECTED.json", result)
        print(json.dumps({"status": result["status"], "collected_sha256": c.sha(root / "COLLECTED.json")}, sort_keys=True))
        return result
    except BaseException as error:
        c.write_json(root / "COLLECTION_FAILED.json", {"schema": c.PROFILE + ".failed-collection",
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "already_verified_original_tasks": [row["planned"]["execution_key"] for row in records],
            "overall_execution_qualification": False, "new_model_calls": 0, "new_provider_calls": 0})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("updates", "final"))
    for name in ("protocol", "protocol-sha256", "source-manifest", "task-map", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--cohort-ready"); parser.add_argument("--cohort-ready-sha256")
    collect(parser.parse_args())
