"""Read original completed or failed native prefixes; do not replay a model."""
from pathlib import Path

from research.cell_federation.memory_router_adapter.io_bound import MAX_CONTROL, read_bounded
from research.cell_federation.memory_router_adapter.records import decoded, require
from .native_readback_v1 import inspect, failed_prefix
from .control_support_v1 import status_view, worker_view

APIS = ("artifact_from_bytes", "port_from_bytes", "feedback_gain", "head_edit_bound", "raw_predict_q12")


def read_json_if_present(path):
    return decoded(read_bounded(path, MAX_CONTROL)) if path.is_file() else None


def collect(control):
    root = control.root/"native"
    rows = []
    totals = {name:dict(requests=0, returns=0, successes=0) for name in APIS}
    unknown = False
    for directory in sorted(path for path in root.iterdir() if path.is_dir()):
        require(len(rows) < 64, "bounded_native_attempt_directory_inventory")
        row = dict(directory=str(directory), complete_prefix=False, counts=None,
            original_child=None, error=None, failed_prefix=None)
        try:
            start = read_json_if_present(directory/"ATTEMPT_START.json")
            require(start is not None, "actual_native_start_record")
            row["execution_id"], row["operation"] = start["execution_id"], start["operation"]
            row["original_child"] = read_json_if_present(directory/"CHILD_FINISH.json")
            row["original_failure"] = read_json_if_present(directory/"FAILURE.json")
            request = read_bounded(directory/"REQUEST.json", 65536)
            prefix = inspect(directory/"rust", request, start["execution_id"])
            row["complete_prefix"] = True
            row["counts"] = prefix.result["counters"]
            row["outcome_status"] = prefix.result["outcome"]["status"]
            row["journal_binding"] = prefix.result["journal"]
            for name in APIS:
                for kind in ("requests", "returns", "successes"):
                    value = row["counts"][name][kind]
                    require(type(value) is int and value >= 0, "actual_native_counter_word")
                    totals[name][kind] += value
            child = row["original_child"]
            require(child is not None and child["confirmed_quiescent"] is True
                    and child["returncode"] == 0 and child["reason"] is None
                    and child["authority_completion_recorded"] is True
                    and type(child["pid"]) is int
                    and child["wait4_rusage"]["pid"] == child["pid"]
                    and row["original_failure"] is None,
                    "actual_native_terminal_or_late_failure")
        except BaseException as exc:
            unknown = True
            row["error"] = dict(type=type(exc).__name__, message=str(exc))
            try:
                execution = row.get("execution_id")
                if execution is not None:
                    row["failed_prefix"] = failed_prefix(directory/"rust", execution)
            except BaseException as prefix_error:
                row["prefix_readback_error"] = dict(type=type(prefix_error).__name__,
                                                   message=str(prefix_error))
        rows.append(row)
    port = status_view(control.port)
    workers = tuple(worker_view(worker) for worker in control.workers)
    history, snapshot = control.owner.histories(), control.owner.snapshot()
    returned_actions = [row for row in control.actions
                        if row["method_returned"] is True and row["status"] == "returned"]
    publication_kinds = {}
    for kind, *_ in history["publications"]:
        publication_kinds[kind] = publication_kinds.get(kind, 0)+1
    risk_events = tuple(decoded(raw) for raw in control.risk.events())
    native_pids = tuple(row["original_child"]["pid"] for row in rows
        if row["original_child"] is not None and type(row["original_child"].get("pid")) is int)
    public_success = (not unknown and not port["failed"] and not snapshot.poisoned
        and all(row["status"] == "returned" and row["method_returned"] is True
                and "terminal_persistence_error" not in row for row in control.actions))
    return dict(native_rows=rows, complete_prefix_counts=totals,
        counts_scope="complete durable API prefixes only; incomplete per-child observations retained separately",
        any_incomplete_or_failed_native_observation=unknown,
        unobserved_native_tail=None if any(not row["complete_prefix"] for row in rows) else 0, observed_native_pids=native_pids,
        native_attempt_directories=len(rows), public_return_path_complete=public_success,
        port=port, host_workers=workers,
        host_pair_requests=sum(row["actual_pair_requests"] for row in workers),
        host_pair_returns=sum(row["actual_pair_returns"] for row in workers),
        owner_action_requests=len(control.actions), owner_action_returns=len(returned_actions),
        owner_publication_marks=len(history["publications"]), publication_kinds=publication_kinds,
        actual_state_transition_clock=snapshot.transition,
        actual_current_prefix=snapshot.prefix, current_owner_poisoned=snapshot.poisoned,
        risk_observation_records=len(risk_events),
        risk_snapshot_returns=sum(row.get("actual_ledger_snapshot_returned") is True
                                  for row in risk_events),
        host_gain_row_checks_from_complete_validated_returns=(
            128*totals["feedback_gain"]["successes"] if public_success else None),
        host_partial_validation_work_unknown=not public_success,
        created_risk_trials=0, new_ledger_creates=0, HIA_calls=0)


def require_success(accounting, protocol):
    expected = protocol["success_budget"]
    require(accounting["public_return_path_complete"] is True
            and accounting["unobserved_native_tail"] == 0
            and accounting["native_attempt_directories"] == expected["actual_rust_children"]
            and len(set(accounting["observed_native_pids"])) == expected["actual_rust_children"],
            "all_actual_rust_children_and_public_returns")
    counts = accounting["complete_prefix_counts"]
    for name in APIS:
        require(counts[name] == dict(requests=expected[name], returns=expected[name],
                                     successes=expected[name]),
                "exact_actual_api_request_return_success_counts:"+name)
    require(sum(counts[name]["requests"] for name in APIS) == expected["total_outer_api_methods"]
            and sum(counts[name]["requests"]+counts[name]["returns"] for name in APIS)
                == expected["paired_api_entries_and_returns"],
            "complete_actual_api_totals")
    require(accounting["host_pair_requests"] == expected["host_pair_requests"]
            and accounting["host_pair_returns"] == expected["host_pair_returns"]
            and all(not row["busy"] and not row["failed"] for row in accounting["host_workers"]),
            "all_actual_host_pair_calls")
    require(accounting["owner_action_requests"] == accounting["owner_action_returns"] == 13
            and accounting["owner_publication_marks"] == expected["total_owner_publications"]
            and accounting["publication_kinds"] == dict(entry=1, transition=4,
                stage_metadata=6, diagnostic_metadata=1)
            and accounting["actual_state_transition_clock"] == 4
            and accounting["actual_current_prefix"] == 36864
            and not accounting["current_owner_poisoned"], "actual_owner_publications_and_clock")
    require(accounting["risk_observation_records"] == accounting["risk_snapshot_returns"]
                == expected["read_only_risk_snapshot_returns"]
            and accounting["host_gain_row_checks_from_complete_validated_returns"]
                == expected["host_gain_row_checks"]
            and not accounting["host_partial_validation_work_unknown"],
            "risk_and_completed_gain_validation_denominators")
