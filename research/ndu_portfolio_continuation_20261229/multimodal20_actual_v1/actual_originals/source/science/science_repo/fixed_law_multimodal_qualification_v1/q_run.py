"""One phase: fixed public calls, durable originals, then independent checks."""
from .q_contract import CASE_IDS
from .q_candidate import collect, counters, delta


def require(ok, code):
    if not ok:
        raise AssertionError(code)


def execute(store, clock, state, bundle, source):
    rows = collect(store, clock, state, bundle, source)
    require(state["candidate_completed_ids"] == list(CASE_IDS), "COMPLETE_CANDIDATE_ORDER")
    require(state["fixture_factory_attempts"] == state["fixture_factory_returns"] == 1,
            "ONE_FIXED_FIXTURE_FACTORY")
    rows.extend(store.identity(name) for name in ("SOURCE_BEFORE.json", "RESOURCE_BEFORE.json"))
    require(len(rows) == 84 and len({row["path"] for row in rows}) == 84,
            "COMPLETE_PRE_REFERENCE_ORIGINALS")
    clock.check()
    seal = store.seal("ALL_TWENTY_CANDIDATES_COMPLETE", rows, dict(
        attempts=state["candidate_attempts"], returns=state["candidate_returns"],
        expected_refusals=state["expected_refusals"],
        optimize_entries=state["optimize_entries"],
        evaluate_at_entries=state["evaluate_at_entries"],
        library_initial=state["library_initial"],
        library_final=state["library_final_candidate"]))
    # Neither independent reference nor the relation checker is imported before this seal.
    from .q_reference import run
    reference = run(store, clock, state, bundle, source, seal)
    from categorical256_ndu_interval_v1 import interval_fixed as fixed, elementary
    final = counters(fixed, elementary)
    require(final == state["library_final_candidate"], "REFERENCE_USED_CANDIDATE_ARITHMETIC")
    total = delta(state["library_initial"], final)
    summed = dict.fromkeys(total, 0)
    units = attempted = metered = 0
    by_kind = {}
    from .q_capture import decode
    for name in CASE_IDS:
        clock.check()
        item = store.read("cases/" + name + "/CHECK.json")
        work = decode(item["work"])
        for key, value in item["library_delta"].items():
            summed[key] += value
        units += work["reserved_units"]
        attempted += work["attempted_units"]
        metered += work["metered_entries"]
        for key, value in work["by_kind"].items():
            by_kind[key] = by_kind.get(key, 0) + value
    require(total == summed, "CROSS_CALL_CUMULATIVE_LIBRARY")
    require(total["elementary.inverse_calls"] == reference["mathematical_backups"] == 5,
            "CANDIDATE_ACTUAL_INVERSE_COUNT")
    require(total["elementary.inverse_point_calls"] <= 10
        and total["elementary.inverse_iterations"] <= 1280
        and total["elementary.h_evaluations"] <= 1285, "M9_INVERSE_WORK_CAP")
    require(total["elementary.cosh_series_terms"] <= 103600
        and total["elementary.log_series_terms"] <= 164480
        and total["fixed.integer_square_root_calls"] <= 10330,
        "M9_SERIES_AND_SQRT_CAP")
    require(state["analytic_relation_calls"] == state["analytic_relation_returns"] == 1,
            "ONE_POST_REFERENCE_RELATION_CHECK")
    clock.check()
    store.verify_seal(seal)
    return dict(schema="fixed-law-multimodal-qualification.v1", passed=True,
        candidates=dict(attempts=state["candidate_attempts"],
            returns=state["candidate_returns"], expected_refusals=state["expected_refusals"],
            optimize_entries=state["optimize_entries"],
            evaluate_at_entries=state["evaluate_at_entries"], ids=list(CASE_IDS)),
        reference=reference, candidate_seal=seal,
        cumulative_candidate_work=dict(reserved_units=units, attempted_units=attempted,
            metered_entries=metered, by_kind=by_kind, library_observed=total),
        planned_candidate_points=11, planned_mathematical_backups=5,
        scope="FIXED_PAIRED_SYNTHETIC_MODALITY_TASKS_ONLY",
        declared_task_global_optimum_scope="Complete declared paid catalogs only",
        utility_coefficients_optimized=False, every_search_gap_closed=False,
        natural_calibration_error=None, actual_online_planning_fee=None,
        actual_model_invocations=0, training_calls=0, finite_differences=0,
        execution_permission="DENY_ALL", authoritative_outer_exit_zero_required=True)
