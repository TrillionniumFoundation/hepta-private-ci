"""Independent joined-record audit of actual public-memory stopping policies."""

import json
from pathlib import Path

from .model_protocol import digest, file_sha
from .software_alpha import observation_contract
from .software_memory_audit import validate_outcome
from .software_memory_policy import select
from .software_source_checker import cost_protocol, write_new
from .software_source_checker_worker import CHECKPOINT_SHA, checked_roster, public_pair, read_protocol
from .source_memory_cold import load_checkpoint


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def independent_order(pair, strategy, saved, memories):
    default = sorted(range(2), key=lambda index: pair[index]["task_id"])
    forecast = None if strategy == "sha" else select(memories[strategy], pair, saved["calibration"])
    proposed = forecast is not None and forecast["decision"] == "propose_candidate"
    order = [forecast["selected_index"], 1-forecast["selected_index"]] if proposed else default
    return order, default, forecast, not proposed


def audit_cost_study(directory, checkpoint, output_name="AUDIT.json"):
    root = Path(directory)
    execution = json.loads((root/"EXECUTION.json").read_text())
    protocol = read_protocol(root/"PROTOCOL.json", execution["protocol_sha256"])
    roster = checked_roster(json.loads((root/"COHORT.json").read_text()))
    if file_sha(root/"COHORT.json") != execution["cohort_sha256"]:
        raise ValueError("original source roster changed after execution")
    saved, memories = load_checkpoint(checkpoint, CHECKPOINT_SHA)
    by_item = {item["pair_id"]: item for item in roster}
    gates = dict(protocol_exact=protocol == cost_protocol(), complete_execution=execution["status"] == "COMPLETED",
        all_eight_blocks=len(execution["blocks"]) == 8, unique_fresh_processes=True,
        worker_sources=True, full_pair_rosters=True, actual_outcomes=True, decisions_reproduced=True,
        decision_before_feedback=True, complete_attempts=True, exact_stopping=True,
        missing_targets_remain_null=True, immutable_memory=True, stable_repeated_observations=True,
        zero_neural_or_fitting=True, costs_complete=True)
    groups = {item["source_group"] for item in roster}
    population_groups = {}
    for item in roster:
        population_groups.setdefault(item["population"], {}).setdefault(item["cases"][0]["family"], set()).add(item["source_group"])
    shape = (len(roster) == 72 and len(groups) == 24 and len(population_groups) == 2
        and all(len(families) == 6 and all(len(value) == 2 for value in families.values()) for families in population_groups.values())
        and all(sum(item["source_group"] == group for item in roster) == 3 for group in groups)
        and all(group.rsplit("/", 1)[-1] in ("0", "1") for group in groups))
    summaries, observed_values, pids, group_costs = [], {}, [], {}
    total_attempts, returned_outcomes, incomplete_blocks = 0, 0, []
    for position, process in enumerate(execution["blocks"]):
        block = process["block"]
        gates["all_eight_blocks"] &= position < len(protocol["blocks"]) and block == protocol["blocks"][position]
        path = root/block["id"]
        if not (path/"RESULT.json").is_file():
            gates["complete_execution"] = False
            attempts, operations = rows(path/"attempts.jsonl"), rows(path/"operations.jsonl")
            total_attempts += len(attempts)
            returned_outcomes += sum("outcome" in row for row in operations)
            incomplete_blocks.append(dict(block=block, observed_attempts=len(attempts),
                returned_outcomes=sum("outcome" in row for row in operations), worker_result_present=False))
            continue
        worker = json.loads((path/"RESULT.json").read_text())
        original_process = json.loads((root/(block["id"]+"-process.json")).read_text())
        gates["worker_sources"] &= (original_process["block"] == block and original_process["process"] == process["process"]
            and process.get("worker_result_sha256") == file_sha(path/"RESULT.json")
            and worker["plan"]["protocol_sha256"] == execution["protocol_sha256"]
            and worker["plan"]["cohort_sha256"] == execution["cohort_sha256"]
            and worker["plan"]["checkpoint_sha256"] == CHECKPOINT_SHA and worker["plan"]["block"] == block)
        gates["complete_execution"] &= (worker["status"] == "COMPLETED" and process["process"]["returncode"] == 0
            and not process["process"]["timed_out"] and worker["plan"]["pid"] == process["process"]["pid"])
        pids.append(worker["plan"]["pid"])
        decisions, pairs = rows(path/"decisions.jsonl"), rows(path/"pairs.jsonl")
        attempts, operations = rows(path/"attempts.jsonl"), rows(path/"operations.jsonl")
        total_attempts += len(attempts)
        returned_outcomes += sum("outcome" in row for row in operations)
        if worker["status"] != "COMPLETED":
            incomplete_blocks.append(dict(block=block, observed_attempts=len(attempts),
                returned_outcomes=sum("outcome" in row for row in operations), worker_result_present=True))
        decision_map = {row["pair_id"]: row for row in decisions}
        operation_map = {row["operation_id"]: row for row in operations}
        expected_ids = [item["pair_id"] for item in (list(reversed(roster)) if block["reverse_roster"] else roster)]
        gates["full_pair_rosters"] &= (len(decision_map) == len(decisions) == len(roster) and pairs == worker["pairs"]
            and [row["pair_id"] for row in pairs] == expected_ids and set(decision_map) == set(by_item))
        gates["complete_attempts"] &= (len(operation_map) == len(operations) == len(attempts)
            == worker["actual_program_attempts"] == worker["completed_contract_observations"]
            and {row["operation_id"] for row in attempts} == set(operation_map)
            and all(row["status"] == "completed" and row["kind"] == "policy_program_check" for row in operations))
        strategy = block["strategy"]
        expected_snapshot = digest(memories[strategy].snapshot()) if strategy != "sha" else None
        gates["immutable_memory"] &= (worker.get("cold_restore", {}).get("snapshot_sha256") == expected_snapshot
            and worker.get("after_snapshot_sha256") == expected_snapshot)
        gates["zero_neural_or_fitting"] &= (worker["new_fits"] == worker["new_model_forwards"] == worker["online_updates"] == 0
            and worker["actual_neural_counters"] == dict(assessments=0, forward_passes=0, input_tokens=0))
        calls, success, exhausted, proposed, false_proposed = 0, 0, 0, 0, 0
        for row in pairs:
            item, decision = by_item[row["pair_id"]], decision_map[row["pair_id"]]
            pair = public_pair(item["cases"])
            order, default, forecast, fallback = independent_order(pair, strategy, saved, memories)
            gates["decisions_reproduced"] &= (decision["order"] == order and decision["default_sha_order"] == default
                and decision["selection"] == forecast and decision["fallback_to_sha"] is fallback
                and decision["candidate_ids"] == [case["task_id"] for case in pair]
                and decision["observations_visible_before_order"] == 0
                and row["decision_sha256"] == digest(decision)
                and decision["parameter_sha256"] == (digest(memories[strategy].counts) if strategy != "sha" else None))
            targets, indices = [None, None], []
            for observed in row["observations"]:
                index, outcome = observed["index"], observed["outcome"]
                operation = operation_map[observed["operation_id"]]
                actual = validate_outcome(item["cases"][index], outcome)
                gates["actual_outcomes"] &= (observation_contract(outcome)["status"] == "OBSERVED_IN_CONTRACT"
                    and operation["outcome"] == outcome and operation["context"] == dict(pair_id=item["pair_id"],
                        candidate_index=index, case_id=item["cases"][index]["task_id"], decision_sha256=digest(decision)))
                gates["decision_before_feedback"] &= decision["recorded_unix_ns"] < operation["started_unix_ns"]
                targets[index], indices = actual, indices+[index]
                key = (item["pair_id"], index)
                if key in observed_values:
                    gates["stable_repeated_observations"] &= observed_values[key] == outcome["observed"]
                observed_values[key] = outcome["observed"]
            gates["missing_targets_remain_null"] &= targets == row["targets"]
            valid_prefix = indices == row["executed_indices"] == order[:len(indices)] and len(indices) in (1, 2)
            valid_prefix &= all(targets[index] is True for index in indices[:-1])
            terminal = "VERIFIED_SUCCESS" if indices and targets[indices[-1]] is False else "EXHAUSTED_NO_SUCCESS"
            gates["exact_stopping"] &= (valid_prefix and row["terminal"] == terminal and row["failure"] is None
                and (terminal != "EXHAUSTED_NO_SUCCESS" or len(indices) == 2)
                and row["successful_index"] == (indices[-1] if terminal == "VERIFIED_SUCCESS" else None))
            calls += len(indices)
            success += terminal == "VERIFIED_SUCCESS"
            exhausted += terminal == "EXHAUSTED_NO_SUCCESS"
            proposed += not fallback
            false_proposed += not fallback and targets[order[0]] is True
            key = (block["comparison"], item["source_group"], strategy)
            group_costs[key] = group_costs.get(key, 0)+len(indices)
        summaries.append(dict(block=block, calls=calls, successful_pairs=success, exhausted_pairs=exhausted,
            program_check_attempts=len(attempts), returned_program_outcomes=sum("outcome" in row for row in operations),
            proposals=proposed, false_proposals=false_proposed, fresh_process_wall_ns=process["process"]["fresh_process_wall_ns"],
            full_child_cpu_ns=process["process"]["child_cpu_ns"], cold_restore=worker.get("cold_restore"),
            resident_pair_wall_ns=sum(row["resident_cost"]["wall_ns"] for row in pairs),
            final_pair_recording_wall_ns=sum(row["wall_ns"] for row in worker.get("pair_recording_costs", []))))
        gates["costs_complete"] &= (len(worker.get("pair_recording_costs", [])) == len(roster)
            and all(process["process"][key] >= 0 for key in ("fresh_process_wall_ns", "child_cpu_ns")))
    gates["unique_fresh_processes"] = len(set(pids)) == len(pids) == 8
    gates["bounded_actual_calls"] = total_attempts <= 1152
    comparisons = {}
    for comparison in ("identity", "alpha"):
        selected = [row for row in summaries if row["block"]["comparison"] == comparison]
        by_strategy = {strategy: [row for row in selected if row["block"]["strategy"] == strategy]
                       for strategy in ("sha", comparison)}
        complete = gates["complete_execution"] and len(selected) == 4 and all(len(values) == 2 for values in by_strategy.values())
        comparisons[comparison] = dict(complete_paired_comparison=complete,
            paired_group_mean_call_differences=[dict(source_group=group,
                candidate_minus_sha=(group_costs.get((comparison, group, comparison), 0)-group_costs.get((comparison, group, "sha"), 0))/2 if complete else None)
                for group in sorted(groups)],
            strategies={strategy: dict(repetitions=len(values), calls=sum(row["calls"] for row in values),
                mean_full_block_wall_ns=sum(row["fresh_process_wall_ns"] for row in values)/len(values) if values else None)
                for strategy, values in by_strategy.items()})
    result = dict(schema="hepta.source-memory-checker-cost-audit.v1",
        measurement_status="MEASUREMENTS_PASS" if all(gates.values()) and shape else "HOLD",
        audit_gates=gates, registered_size_gate=shape, blocks=summaries, comparisons=comparisons,
        distinct_source_groups=len(groups), source_pairs=len(roster),
        actual_program_calls=total_attempts if gates["complete_execution"] and gates["complete_attempts"] else None,
        program_check_attempts=total_attempts, returned_program_outcomes=returned_outcomes, incomplete_blocks=incomplete_blocks,
        audit_only_program_calls=0, new_model_forwards=0, new_fits=0, independent_samples_added_by_timing=0,
        source_membership_scope="exact parent-provided roster and first-two-group shape; parent confirmation audit binds its generator",
        policy_phase_wall_ns=execution["policy_phase_wall_ns"], historical_fit_cost_included=False,
        historical_cost_scope="original TRAIN/program/calibration ledger retained separately; no finite break-even claim here",
        authority=False, adoption_status="NO_ADOPTION", seven_cell_superiority=False)
    write_new(root/output_name, result)
    return result
