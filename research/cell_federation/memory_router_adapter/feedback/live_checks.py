"""Registered case accounting and full-suite limits; no backend execution."""
from ..records import encoded, require


def check_case(case, cost, risk_record):
    require(cost is not None and not cost["completion_unknown"]
            and not cost["retention_errors"], "live_feedback_incomplete_retention")
    cap, counts = case["maximum"], cost["counters"]
    n, pairs = cap["rust_children"], cap["host_pair_requests"]
    require(all(counts.get(key, 0) == n for key in
        ("child_wrapper_attempts", "rust_function_entries", "rust_function_returns")),
        "live_feedback_actual_Rust_forwarding_counts")
    require(all(counts.get(key, 0) == pairs for key in
        ("pair_wrapper_attempts", "host_function_entries", "host_function_returns")),
        "live_feedback_actual_host_forwarding_counts")
    reads, host, owner = (cost["actual_readout_accounting"],
                         cost["actual_host_accounting"], cost["owner_observation"])
    require(reads is not None and not reads["uncertain"] and not reads["unknown_child_executions"]
            and reads["actual_unobserved_calls"] == 0
            and reads["consumed_labels"] == reads["attempt_records"]
            == reads["privately_issued_origins"] == reads["complete_original_results"]
            == reads["known_rust_children"] == reads["actual_rust_children"]
            == reads["fixture_postreturn_checks"] == n,
            "live_feedback_complete_actual_readout_prefix")
    methods = reads["counters_from_complete_journals"]
    for name in ("artifact_from_bytes", "port_from_bytes", "raw_predict_q12"):
        require(methods[name] == dict(requests=n, returns=n, successes=n),
                "live_feedback_actual_method_count:"+name)
    require(methods["head_edit_bound"] == dict(requests=0, returns=0, successes=0),
            "live_feedback_no_unregistered_head_bound_calls")
    require(host is not None and host["actual_host_pair_requests"]
            == host["actual_host_pair_returns"] == pairs, "live_feedback_original_host_prefix")
    require(owner is not None and owner["consumed_origins"] == n
            and owner["attempted_readout_labels"] == n+int(case["id"] == "L04")
            and owner["poisoned"] is (case["id"] != "L01"),
            "live_feedback_owner_exposures_and_failure_state")
    publications = owner["publications"]
    require(publications["transition_publications"] == cap["transition_publications"]
            and publications["cold_initializations"] == cap["cold_initializations"]
            and publications["closure_publications"] == cap["closure_publications"]
            and publications["other_diagnostic_publications"] == 0
            and publications["total_publications"] == sum(cap[key] for key in (
                "transition_publications", "cold_initializations", "closure_publications")),
            "live_feedback_publication_categories")
    expected_risk = {"L01":249, "L02":4, "L03":5, "L04":6}[case["id"]]
    require(cost["risk_observations"] == cost["actual_risk_snapshot_returns"] == expected_risk
            and not cost["risk_return_tail_unknown"], "live_feedback_actual_read_only_risk_returns")
    retained = cost["risk_status"]
    require(retained is not None and not retained["failed"]
            and encoded(retained["last"]["plan"]) == encoded(risk_record["plan"])
            and retained["last"]["plan_binding"] == risk_record["plan_binding"]
            and encoded(retained["last"]["allocations"]) == encoded(risk_record["existing_allocations"]),
            "live_feedback_existing_risk_prefix_unchanged")
    require(cost["existing_risk_file_after"]["sha256"] == risk_record["sha256_before"]
            and cost["existing_risk_file_after"]["bytes"] == risk_record["bytes"],
            "live_feedback_existing_database_not_modified")
    for kind, expected_epoch, allowed in (("MODEL", 0, 1),
            ("INPUT", int(case["id"] == "L04"), 0 if case["id"] == "L04" else len(
                case.get("context_queries", (case.get("context_query"),))))):
        epoch, keys, unresolved, failed = cost["authority"][kind]["status"]
        require(epoch == expected_epoch and len(keys) == allowed and not unresolved and not failed,
                "live_feedback_authority_completion:"+kind)
    return dict(rust_children=n, actual_raw_predictions=n, methods=methods,
        actual_host_pair_requests=pairs, actual_host_pair_returns=pairs,
        source_implied_internal_artifact_decodes=2*n,
        source_implied_decode_count_is_not_additional_prediction=True,
        actual_risk_snapshot_returns=expected_risk,
        fixture_postreturn_checks=reads["fixture_postreturn_checks"],
        **publications, uncertainty=False)


def check_suite(rows, global_work):
    require([row["case"] for row in rows] == ["L01", "L02", "L03", "L04"]
            and all(row["passed"] and row["actual"] is not None for row in rows),
            "live_feedback_exact_four_case_suite")
    fields = ("rust_children", "actual_raw_predictions", "actual_host_pair_requests",
              "actual_host_pair_returns", "transition_publications", "cold_initializations",
              "closure_publications", "total_publications", "actual_risk_snapshot_returns",
              "fixture_postreturn_checks", "source_implied_internal_artifact_decodes")
    result = {key:sum(row["actual"][key] for row in rows) for key in fields}
    require(result == dict(rust_children=128, actual_raw_predictions=128,
        actual_host_pair_requests=245, actual_host_pair_returns=245,
        transition_publications=122, cold_initializations=5, closure_publications=2,
        total_publications=129, actual_risk_snapshot_returns=264,
        fixture_postreturn_checks=128, source_implied_internal_artifact_decodes=256),
        "live_feedback_exact_registered_cost_denominators")
    require(global_work == dict(rust_entries=128, host_entries=245),
            "live_feedback_global_before_call_budget")
    result.update(outer_API_requests=384, outer_API_returns=384,
                  head_edit_bound_calls=0, ordinary_execute_calls=0, hia_calls=0,
                  new_ledger_creates=0, new_statistical_reservations=0,
                  training_updates=0, fixed_point_iterations=0)
    return result
