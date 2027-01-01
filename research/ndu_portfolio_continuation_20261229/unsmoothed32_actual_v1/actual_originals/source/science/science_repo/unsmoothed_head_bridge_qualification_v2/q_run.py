"""A complete candidate seal precedes every checker and independent numeric reference."""
from .q_contract import CASE_IDS
from .q_candidate import collect
from .q_work import counters, delta


def require(ok, name):
    if not ok:
        raise AssertionError(name)


def execute(store, clock, state, bundle, source):
    rows = collect(store, clock, state, bundle, source)
    require(state["candidate_completed_ids"] == list(CASE_IDS)
        and state["fixture_factory_attempts"] == state["fixture_factory_returns"] == 3,
        "COMPLETE_FIXED32")
    rows.extend(store.identity(n) for n in ("SOURCE_BEFORE.json", "RESOURCE_BEFORE.json"))
    require(len(rows) == len({row["path"] for row in rows}) == 135, "FULL_PRESEAL_ORIGINALS")
    clock.check()
    seal = store.seal("ALL32_CANDIDATES_COMPLETE", rows, dict(
        attempts=32, returns=11, expected_refusals=21, row_calls=24, point_calls=4, batch_calls=4,
        library_initial=state["library_initial"],
        library_final=state["library_final_candidate"]))
    from .q_reference import run
    reference = run(store, clock, state, bundle, source, seal)
    from categorical256_ndu_interval_v1 import interval_fixed as fixed, elementary
    final = counters(fixed, elementary)
    require(final == state["library_final_candidate"], "REFERENCE_DID_NOT_CALL_CANDIDATE_LIBRARY")
    total = delta(state["library_initial"], final)
    summed = dict.fromkeys(total, 0)
    for name in CASE_IDS:
        clock.check()
        observed = store.read("cases/" + name + "/CHECK.json")["library_delta"]
        for key in summed:
            summed[key] += observed[key]
    require(total == summed, "ALL_PUBLIC_LIBRARY_DELTAS")
    require(total["elementary.inverse_calls"] == 1
        and total["elementary.inverse_point_calls"] <= 2
        and total["elementary.inverse_iterations"] <= 256
        and total["elementary.h_evaluations"] <= 257
        and total["elementary.cosh_series_terms"] <= 20720
        and total["elementary.log_series_terms"] <= 32896
        and total["fixed.integer_square_root_calls"] <= 2066, "ONE_BACKUP_LIBRARY_CAPS")
    cumulative = reference["candidate_work"]
    kinds = cumulative["solver_by_kind"]
    require(kinds.get("evaluation_attempt") == 2 and kinds.get("joint_leaf_term") == 6
        and kinds.get("exact_leaf_product") == 12 and kinds.get("range_reduction") == 54,
        "NEW_DOMAIN_ACTUAL_POINT_COUNTERS")
    require(cumulative["bridge_reserved"] <= 428836
        and cumulative["bridge_attempted"] <= 428837
        and cumulative["solver_reserved"] <= 320000000, "CROSS_CALL_ACCOUNTING")
    clock.check()
    store.verify_seal(seal)
    return dict(schema="head-bridge32.qualification.v2", passed=True,
        candidate_count=32, candidate_returns=11, expected_refusals=21,
        row_calls=24, point_calls=4, batch_calls=4, ids=list(CASE_IDS),
        original28_unchanged=True, new_batch_coverage=True, candidate_seal=seal,
        reference=reference, library_observed=total,
        candidate_units=cumulative,
        planned_reservations=dict(row_groups=130032, batch_groups=1387016,
                                  solver_units=320000000),
        host_cost=None, producer_error_bound=None, ideal_head_error_bound=None,
        natural_calibration_error=None, actual_model_invocations=0, training_calls=0,
        directional_moments_calls=0, old_quantizer_calls=0, finite_differences=0,
        execution_permission="DENY_ALL", authoritative_outer_exit_zero_required=True)
