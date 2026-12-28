"""Separate request/return/publication denominators and finite-control checks."""
import traceback

from .readback import APIS
from .records import require

COUNT_KEYS = (
    "rust_child_entries", "rust_child_returns", "owner_slot_invocations", "owner_slot_returns",
    "owned_host_worker_entries", "owned_host_worker_returns",
    "host_pair_requests", "host_pair_returns", "forwarded_original_pair_requests",
    "forwarded_original_pair_returns", "worker_pair_requests", "worker_pair_returns",
    "risk_observe_requests", "risk_observe_returns", "actual_risk_snapshot_requests",
    "actual_risk_snapshot_returns", "fixture_ledger_create_requests", "fixture_ledger_create_returns",
    "fixture_reservation_requests", "fixture_reservation_returns",
    "cell_state_publications", "context_publications", "closed_contexts",
    "local_artifact_adoptions",
)
LIMITS = {
    "rust_child_entries":"rust_child_entries_max", "rust_child_returns":"rust_child_returns_max",
    "owner_slot_invocations":"owner_slot_invocations_max",
    "owned_host_worker_entries":"owned_host_worker_entries_max",
    "host_pair_requests":"host_pair_function_requests_max",
    "host_pair_returns":"host_pair_function_returns_max",
    "cell_state_publications":"cell_state_publications_max",
    "actual_risk_snapshot_requests":"risk_observer_snapshot_requests_max",
    "actual_risk_snapshot_returns":"risk_observer_snapshot_returns_max",
}
RUST = dict(zip(("Q0"+str(i) for i in range(1, 10)), (4, 2, 0, 0, 0, 1, 2, 1, 1)))


def error_record(error):
    return dict(error_type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(error))[:32768])


def observed(cost):
    require(cost is not None and not cost.get("completion_unknown")
            and cost["counts"] is not None and cost["accounting"] is not None,
            "query_actual_accounting_unavailable")
    accounting, counts = cost["accounting"], cost["counts"]
    require(accounting["actual_rust_children"] is not None and not accounting["uncertain"]
            and counts["risk_snapshot_unreturned_remainder"] == 0
            and counts["worker_status_unobserved"] == 0, "query_unknown_computation_tail")
    value = {key: counts.get(key, 0) for key in COUNT_KEYS}
    require(all(type(v) is int and v >= 0 for v in value.values()), "query_exact_nonnegative_counts")
    value.update(actual_rust_children=accounting["actual_rust_children"],
        methods=accounting["counters_from_complete_original_journals"],
        actual_initial_predictions=accounting["initial_predictions"],
        actual_candidate_predictions=accounting["candidate_predictions"])
    return value


def check_case(plan, cost, prefixes):
    require(cost is not None and not cost["cleanup_errors"], "query_case_cleanup_incomplete")
    counts, case, budget = observed(cost), plan["id"], plan["budget"]
    for key, limit in LIMITS.items():
        require(counts[key] <= budget[limit], "query_registered_actual_ceiling:"+key)
    n = RUST[case]
    require(counts["rust_child_entries"] == counts["rust_child_returns"]
            == counts["actual_rust_children"] == n
            and counts["actual_initial_predictions"] == n
            and counts["actual_candidate_predictions"] == 0, "query_actual_initial_only")
    for api in APIS:
        expected = 0 if api == "head_edit_bound" else n
        require(counts["methods"][api] == dict(requests=expected, returns=expected, successes=expected),
                "query_actual_method_count:"+api)
    owner = cost["owner"]
    transitions = counts["cell_state_publications"]
    pairs = transitions*(1 if plan["scheduler"] == "serial" else 2)
    slots, slot_returns = pairs, pairs
    if case == "Q07":
        pairs += 1
        slots += 2
        slot_returns += 1
    elif case == "Q08":
        pairs, slots, slot_returns = 1, 1, 0
    require(counts["owner_slot_invocations"] == slots and counts["owner_slot_returns"] == slot_returns,
            "owner_slot_not_conflated_with_actual_worker")
    require(all(counts[key] == pairs for key in (
        "owned_host_worker_entries", "owned_host_worker_returns", "host_pair_requests",
        "host_pair_returns", "forwarded_original_pair_requests", "forwarded_original_pair_returns",
        "worker_pair_requests", "worker_pair_returns")), "actual_host_pair_requests_and_returns")
    require(prefixes["actual_host_pairs"] == pairs and prefixes["cell_publications"] == transitions
            and prefixes["actual_context_publications"] == counts["context_publications"],
            "raw_prefix_counts_match_observed_counts")
    closed = owner["completed_contexts"]
    if case in ("Q01", "Q02"):
        H = 4 if case == "Q01" else 2
        risk = 1+sum(4+2*row["context"]["local_transition"]
            +2*((row["context"]["local_transition"]+H-1)//H) for row in closed)
    elif case == "Q07":
        require(len(closed) == 1, "one_original_closed_context")
        T = closed[0]["context"]["local_transition"]
        risk = 8+2*T+2*((T+1)//2)
    else:
        risk = {"Q03":1, "Q04":2, "Q05":2, "Q06":2, "Q08":4, "Q09":6}[case]
    require(counts["risk_observe_requests"] == counts["actual_risk_snapshot_requests"]
            == counts["actual_risk_snapshot_returns"] == risk
            and counts["risk_observe_returns"] == risk-int(case == "Q04"),
            "real_snapshot_return_is_separate_from_observer_refusal")
    require(counts["fixture_ledger_create_requests"] == counts["fixture_ledger_create_returns"] == 1
            and counts["fixture_reservation_requests"] == counts["fixture_reservation_returns"]
            == (2 if case == "Q01" else 1), "external_utility_fixture_setup_count")
    expected_contexts = {"Q01":4, "Q02":2, "Q07":2, "Q08":1, "Q09":1}.get(case, 0)
    expected_closed = {"Q01":4, "Q02":2, "Q07":1}.get(case, 0)
    require(counts["context_publications"] == expected_contexts
            and counts["closed_contexts"] == expected_closed
            and counts["local_artifact_adoptions"] == int(expected_contexts > 0),
            "context_entry_is_not_an_additional_artifact_adoption")
    require(owner["poisoned"] is (case in ("Q04", "Q05", "Q06", "Q07", "Q08", "Q09")),
            "expected_owner_terminal_state")
    return counts


def totals(rows):
    summed = {key:0 for key in (*COUNT_KEYS, "actual_rust_children",
                              "actual_initial_predictions", "actual_candidate_predictions")}
    summed["methods"] = {api:dict(requests=0, returns=0, successes=0) for api in APIS}
    incomplete = []
    for row in rows:
        value = row["observed_counts"]
        if value is None:
            incomplete.append(row["case"])
            continue
        for key in summed:
            if key != "methods":
                summed[key] += value[key]
        for api in APIS:
            for key in ("requests", "returns", "successes"):
                summed["methods"][api][key] += value["methods"][api][key]
    return dict(complete_observed_case_totals=summed, incomplete_cases=incomplete,
        unobserved_remainder=None if incomplete else 0,
        scope="known complete original prefixes; failed/incomplete raw prefixes remain separate")


def check_totals(value, limits):
    require(not value["incomplete_cases"], "query_incomplete_total")
    counts = value["complete_observed_case_totals"]
    for key, limit in LIMITS.items():
        require(counts[key] <= limits[limit], "query_total_ceiling:"+key)
    require(counts["actual_rust_children"] == counts["rust_child_entries"]
            == counts["rust_child_returns"] == counts["actual_initial_predictions"] == 11
            and counts["actual_candidate_predictions"] == 0
            and counts["fixture_ledger_create_returns"] == 9
            and counts["fixture_reservation_returns"] == 10, "query_exact_registered_fixed_work")
    for field in ("requests", "returns", "successes"):
        require(sum(item[field] for item in counts["methods"].values()) == 33,
                "query_exact_registered_methods")
    require(counts["methods"]["head_edit_bound"] == dict(requests=0, returns=0, successes=0),
            "query_no_weight_edit_calls")
