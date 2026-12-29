"""Read actual original owner and producer prefixes, with unknown tails preserved."""
from pathlib import Path

from research.cell_federation.memory_router_adapter.io_bound import MAX_CONTROL, read_bounded
from research.cell_federation.memory_router_adapter.records import decoded, digest, require
from ..online_head_owner.control_accounting_v1 import (
    collect as collect_owner, read_json_if_present)
from ..ridge_producer_v1.readback_v1 import APIS as RIDGE_APIS, failed_prefix, inspect

APIS = ("artifact_from_bytes", "port_from_bytes", "feedback_gain", "head_edit_bound",
        "raw_predict_q12", "ridge_new", "ridge_observe", "ridge_propose")


def producer_observation(control):
    directory = control.root/"producer"
    action, production = control.production_action, control.production
    row = dict(directory=str(directory), entered=action is not None,
        action=action, complete_prefix=False, counts=None, original_child=None,
        original_failure=None, error=None, failed_prefix=None, returned=False)
    if not directory.exists():
        row["unobserved_native_tail"] = (0 if action is None
            or action.get("method_entered") is False else None)
        return row
    execution = "B01.producer"
    try:
        start = read_json_if_present(directory/"PRODUCER_START.json")
        require(start is not None and start["execution_id"] == execution,
                "actual_unique_producer_start")
        row["original_child"] = read_json_if_present(directory/"CHILD_FINISH.json")
        row["original_failure"] = read_json_if_present(directory/"FAILURE.json")
        row["return_ready"] = read_json_if_present(directory/"RETURN_READY.json")
        request = read_bounded(directory/"REQUEST.json", 65536)
        prefix = inspect(directory/"rust", request, execution)
        row.update(complete_prefix=True, counts=prefix.result["counters"],
            outcome_status=prefix.result["outcome"]["status"],
            journal_binding=prefix.result["journal"],
            result_sha256=digest(prefix.result_bytes),
            event_records=len(prefix.events), method_pairs=len(prefix.calls))
        child = row["original_child"]
        require(child is not None and child["confirmed_quiescent"] is True
            and child["returncode"] == 0 and child["reason"] is None and child["errors"] == []
            and child["authority_completion_recorded"] is True
            and type(child["pid"]) is int and child["pid"] > 0
            and child["wait4_rusage"]["pid"] == child["pid"],
            "producer_actual_owned_terminal")
        require(production is not None and action is not None
            and action["method_entered"] is True and action["method_returned"] is True
            and action["verified_candidate_returned"] is True and action["status"] == "returned"
            and "terminal_persistence_error" not in action
            and row["original_failure"] is None and row["return_ready"] is not None
            and production.status == "candidate_ready"
            and production.result_bytes == prefix.result_bytes
            and production.journal_sha256 == digest(prefix.journal_bytes),
            "producer_return_and_private_candidate_not_just_issuance")
        row["returned"] = True
    except BaseException as error:
        row["error"] = dict(type=type(error).__name__, message=str(error))
        try:
            row["failed_prefix"] = failed_prefix(directory/"rust", execution)
        except BaseException as secondary:
            row["prefix_readback_error"] = dict(type=type(secondary).__name__, message=str(secondary))
    row["unobserved_native_tail"] = 0 if row["complete_prefix"] else None
    return row


def collect(control):
    owner = collect_owner(control)
    producer = producer_observation(control)
    counts = {api:dict(requests=0, returns=0, successes=0) for api in APIS}
    for source in (owner["complete_prefix_counts"],
                   producer["counts"] if producer["complete_prefix"] else {}):
        for api, values in source.items():
            require(api in APIS, "known_actual_native_api")
            for key in counts[api]:
                require(type(values[key]) is int and values[key] >= 0, "native_count_word")
                counts[api][key] += values[key]
    child = producer["original_child"]
    pids = tuple(owner["observed_native_pids"])+(
        (child["pid"],) if child is not None and type(child.get("pid")) is int else ())
    returned = owner["public_return_path_complete"] and producer["returned"]
    return dict(owner=owner, producer=producer, complete_prefix_counts=counts,
        observed_native_pids=pids, actual_observed_native_PIDs=len(pids),
        unobserved_native_tail=None if owner["unobserved_native_tail"] is None
            or producer["unobserved_native_tail"] is None else 0,
        public_return_path_complete=returned,
        actual_producer_method_entries=int(control.production_action is not None
            and control.production_action["method_entered"]),
        actual_producer_method_returns=int(control.production_action is not None
            and control.production_action["method_returned"]),
        producer_candidate_verified_return=producer["returned"],
        nested_fresh_solves_source_derived=(counts["ridge_propose"]["successes"]
            if returned else None),
        nested_solve_measurement="source-derived FnOnce fresh solver in accepted proposal; no release test counter",
        host_pair_requests=owner["host_pair_requests"], host_pair_returns=owner["host_pair_returns"],
        owner_action_requests=owner["owner_action_requests"], owner_action_returns=owner["owner_action_returns"],
        owner_publication_marks=owner["owner_publication_marks"], publication_kinds=owner["publication_kinds"],
        actual_state_transition_clock=owner["actual_state_transition_clock"],
        actual_current_prefix=owner["actual_current_prefix"],
        current_owner_poisoned=owner["current_owner_poisoned"],
        risk_snapshot_returns=owner["risk_snapshot_returns"],
        risk_observation_records=owner["risk_observation_records"],
        host_gain_rows_source_derived=owner["host_gain_row_checks_from_complete_validated_returns"],
        host_partial_validation_work_unknown=owner["host_partial_validation_work_unknown"],
        created_risk_trials=0, new_ledger_creates=0, HIA_calls=0,
        original_model_or_control_replays=0)


def require_success(accounting, protocol):
    expected, counts = protocol["success_budget"], accounting["complete_prefix_counts"]
    require(accounting["public_return_path_complete"] is True
        and accounting["unobserved_native_tail"] == 0
        and accounting["actual_observed_native_PIDs"] == expected["actual_rust_children"]
        and len(set(accounting["observed_native_pids"])) == expected["actual_rust_children"]
        and accounting["owner"]["native_attempt_directories"] == expected["owner_rust_children"],
        "all_five_actual_distinct_native_children_and_returns")
    for api in APIS:
        require(counts[api] == dict(requests=expected[api], returns=expected[api],
                                  successes=expected[api]), "actual_bridge_API_budget:"+api)
    require(sum(value["requests"] for value in counts.values()) == expected["total_outer_api_methods"]
        and sum(value["requests"]+value["returns"] for value in counts.values())
            == expected["paired_api_entries_and_returns"]
        and accounting["actual_producer_method_entries"]
            == accounting["actual_producer_method_returns"] == 1
        and accounting["nested_fresh_solves_source_derived"]
            == expected["fresh_ridge_solves_source_derived"],
        "actual_bridge_request_return_and_source_derived_solve_budget")
    require(accounting["host_pair_requests"] == expected["host_pair_requests"]
        and accounting["host_pair_returns"] == expected["host_pair_returns"]
        and all(not row["busy"] and not row["failed"]
                for row in accounting["owner"]["host_workers"]), "actual_four_host_pairs")
    require(accounting["owner_action_requests"] == expected["owner_action_requests"]
        and accounting["owner_action_returns"] == expected["owner_action_returns"]
        and accounting["owner_publication_marks"] == expected["owner_publications"]
        and accounting["publication_kinds"] == dict(entry=1, stage_metadata=1, transition=2)
        and accounting["actual_state_transition_clock"] == expected["owner_transitions"]
        and accounting["actual_current_prefix"] == 49152
        and accounting["current_owner_poisoned"] is False, "same_continuing_owner_publications")
    require(accounting["risk_observation_records"] == accounting["risk_snapshot_returns"]
            == expected["read_only_risk_snapshot_returns"]
        and accounting["host_gain_rows_source_derived"] == expected["owner_gain_rows_source_derived"]
        and accounting["host_partial_validation_work_unknown"] is False,
        "actual_readonly_risk_and_gain_verification_counts")
