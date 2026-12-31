"""Single science phase: fixed candidates, durable seal, then independent reference."""
from .q_contract import CASE_IDS
from .q_candidate import collect, counters, delta
from .q_points import require


def execute(store, clock, state, bundle, source):
    rows = collect(store, clock, state, bundle, source)
    require(state["candidate_completed_ids"] == list(CASE_IDS), "COMPLETE_CANDIDATE_ORDER")
    require(state["fixture_factory_attempts"] == state["fixture_factory_returns"] == 1,
            "ONE_FIXED_FIXTURE_FACTORY")
    rows.extend(store.identity(name) for name in ("SOURCE_BEFORE.json", "RESOURCE_BEFORE.json"))
    clock.check()
    seal = store.seal("ALL_TWENTY_CANDIDATES_COMPLETE", rows, dict(
        attempts=state["candidate_attempts"], returns=state["candidate_returns"],
        expected_refusals=state["expected_refusals"],
        library_initial=state["library_initial"],
        library_final=state["library_final_candidate"]))
    # No reference module or its numeric comparator is imported above this boundary.
    from .q_reference import run
    reference = run(store, clock, state, bundle, source, seal)
    from finite_census_interval_v2 import interval_fixed as fixed, elementary
    final = counters(fixed, elementary)
    require(final == state["library_final_candidate"], "REFERENCE_USED_CANDIDATE_ARITHMETIC")
    total = delta(state["library_initial"], final)
    summed = dict.fromkeys(total, 0)
    units = attempted = metered = 0
    by_kind = {}
    for name in CASE_IDS:
        item = store.read("cases/" + name + "/CHECK.json")
        from .q_capture import decode
        work = decode(item["work"])
        for key, value in item["library_delta"].items():
            summed[key] += value
        units += work["reserved_units"]
        attempted += work["attempted_units"]
        metered += work["metered_entries"]
        for key, value in work["by_kind"].items():
            by_kind[key] = by_kind.get(key, 0) + value
    require(total == summed, "CROSS_CALL_CUMULATIVE_LIBRARY")
    require(total["elementary.inverse_calls"] == reference["mathematical_backups"] <= 22,
            "CANDIDATE_ACTUAL_INVERSE_COUNT")
    require(total["elementary.inverse_point_calls"] <= 44
        and total["elementary.inverse_iterations"] <= 5632
        and total["elementary.h_evaluations"] <= 5654, "OLD_INVERSE_WORK_CAP")
    require(total["elementary.cosh_series_terms"] <= 455840
        and total["elementary.log_series_terms"] <= 723712
        and total["fixed.integer_square_root_calls"] <= 34148,
        "OLD_SERIES_AND_PARTIAL_SQRT_CAP")
    clock.check()
    store.verify_seal(seal)
    return dict(schema="fixed-law-probability-qualification.v1", passed=True,
        candidates=dict(attempts=20, returns=10, expected_refusals=10,
            optimize_entries=17, evaluate_at_entries=3, ids=list(CASE_IDS)),
        reference=reference, candidate_seal=seal,
        cumulative_candidate_work=dict(reserved_units=units, attempted_units=attempted,
            metered_entries=metered, by_kind=by_kind, library_observed=total),
        scope="FIXED_SMALL_LABEL_SYNTHETIC_TASKS_ONLY",
        declared_task_global_optimum_scope="Complete declared paid catalogs only",
        every_search_gap_closed=False, natural_calibration_error=None,
        actual_online_planning_fee=None, actual_model_invocations=0,
        training_calls=0, finite_differences=0, execution_permission="DENY_ALL",
        authoritative_outer_exit_zero_required=True)
