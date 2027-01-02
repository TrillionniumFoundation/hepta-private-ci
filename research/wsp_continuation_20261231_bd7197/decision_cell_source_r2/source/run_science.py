"""Single frozen three-LP scientific body, requiring a separately admitted owner.
No import-time analysis. All IO is through the owner's bounded durable callbacks.
"""
import time
from . import decision_problem as P
from . import exact_lp as L
from . import independent_lp_check as C

def run(archive_raw, global_deadline, guard, emit, save):
    """Owner must provide one invocation, 1 CPU, external timeout and complete custody.
    Proposed budget: work50/CPU40,42/AS512MiB/outer60; no auto retry.
    """
    L.need(type(global_deadline) is float, "BOUND_GLOBAL_DEADLINE")
    started = time.monotonic()
    L.need(0 < global_deadline-started <= 50, "FROZEN_MAX_50_WORK_SECONDS")
    counts = {"setup_entered": 1, "lp_entered": 0, "lp_returned": 0,
              "independent_checks_entered": 0, "independent_checks_returned": 0}
    results = {}
    domain, truth, scope = P.prepare(archive_raw, min(global_deadline, started+5), emit, save)
    counts["setup_returned"] = 1
    P.B.WORK_DEADLINE = global_deadline
    for kind in P.KINDS:
        guard()
        if time.monotonic() >= global_deadline:
            raise TimeoutError("GLOBAL_WORK_DEADLINE")
        emit("MODEL_INTENT", {"kind": kind, "scope": "CONTINUOUS_DIAGNOSTIC_ONLY",
                             "counts": dict(counts)})
        rows, anchor = P.build_lp(domain, truth, kind)
        save(kind+".LP.private.json", {"schema": "hepta.train30.lp-input.v1",
             "kind": kind, "rows": rows, "anchor": anchor,
             "all_original_379_unchanged": True, "truth_rows": 30})
        ar = L.Arithmetic(min(global_deadline, time.monotonic()+12), guard)
        def event(name, payload):
            emit(name, {"kind": kind, **payload})
        counts["lp_entered"] += 1
        try:
            proposal = L.maximize_last(rows, anchor, ar, event)
        except (L.LimitStop, TimeoutError) as exc:
            failure = {"kind": kind, "status": "INCOMPLETE_RESOURCE_LIMIT",
                       "error_class": type(exc).__name__, "message": str(exc),
                       "arithmetic_counts": dict(ar.counts),
                       "no_infeasibility_claim": True}
            save(kind+".INCOMPLETE.private.json", failure)
            emit("MODEL_INCOMPLETE", failure)
            results[kind] = failure
            continue
        counts["lp_returned"] += 1
        save(kind+".PROPOSAL.private.json", proposal)
        L.need(proposal["status"] != "UNBOUNDED_RAY_PROPOSED",
               "UNEXPECTED_RAY_IN_FROZEN_BOUNDED_DOMAIN")
        independent = C.Check(min(global_deadline, time.monotonic()+3), guard)
        counts["independent_checks_entered"] += 1
        try:
            checked = C.check_result(rows, proposal, independent)
        except TimeoutError as exc:
            failure = {"kind": kind, "status": "UNCHECKED_RESOURCE_LIMIT",
                       "error_class": type(exc).__name__, "message": str(exc),
                       "check_counts": dict(independent.counts),
                       "no_infeasibility_or_optimality_claim": True}
            save(kind+".UNCHECKED.private.json", failure)
            emit("MODEL_UNCHECKED", failure)
            results[kind] = failure
            continue
        counts["independent_checks_returned"] += 1
        save(kind+".CHECK.private.json", checked)
        interpretation = C.interpret(kind, checked)
        save(kind+".INTERPRETATION.private.json", interpretation)
        results[kind] = {"status": checked["status"],
                         "primal_lower_bound": checked["primal_lower_bound"],
                         "dual_upper_bound": checked["dual_upper_bound"],
                         "interpretation": interpretation,
                         "proposer_counts": dict(ar.counts),
                         "checker_counts": dict(independent.counts)}
        emit("MODEL_RETURN", {"kind": kind, "status": checked["status"],
                             "counts": dict(counts)})
    return {"schema": "hepta.train30.decision-cell-result.v1", "counts": counts,
            "results": results, "input_scope": scope,
            "all_three_exact_optima_verified":
                all(results.get(k, {}).get("status") == "EXACT_LP_OPTIMUM_VERIFIED"
                    for k in P.KINDS),
            "actual_backend_qualified": False, "actual_correctness_exclusion": None,
            "continuous_points_are_F32_fields": False,
            "F32_candidates_created": 0, "original_C_score_calls": 0,
            "model_encoder_filter_calls": 0, "training_calls": 0, "RNG_calls": 0,
            "new_labels": 0, "heldout_or_exposed_rows": 0,
            "production_adoption": False, "max_correct_subset_solved": False,
            "irreducible_conflict_search_performed": False,
            "full_trajectory_NDU_evaluated": False}
