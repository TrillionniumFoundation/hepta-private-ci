"""Fixed gate decision tree; this revision adds bounded prefix retention."""
import struct
from exact_gate_posterior import Budget, decode_signed_rows, primal_posterior, overlap_posterior
from phase_one_proposal import propose_once
from bind_saved_gate_inputs import bind_saved_inputs


def finite_vector(raw, length, charge):
    if raw is None or type(raw) is not bytes or len(raw) != length * 8:
        return False
    words = struct.unpack("<" + str(length) + "Q", raw)
    charge("returned_vector_finiteness_word_checks", length)
    return all(((w >> 52) & 2047) != 2047 for w in words)


def run_fixed_problem(config, checked, np, linprog, budget_check, writer):
    """Writer must enforce fixed pages/caps and retain every failure prefix.

    The separate frozen runtime binds dependencies, CPU/wall, source readbacks,
    create-only identity and collection. This module never launches itself.
    """
    counters, progress = {}, []
    exact = Budget(budget_check)

    def charge(name, amount, check_deadline=True):
        counters[name] = counters.get(name, 0) + amount
        if check_deadline:
            budget_check()

    def before(meta):
        if counters.get("LP_call_intents", 0) != 0:
            raise ValueError("one phase-I LP only")
        writer.event("LP_ENTER", meta)

    def returned(meta, arrays):
        writer.save_solver_return(meta, arrays)
        writer.event("LP_RETURN", {"raw_vectors_retained": True})

    result, primal, dual = {"status": "UNKNOWN", "proved": False}, None, None
    try:
        raw, origin = bind_saved_inputs(config, checked, charge)
        writer.save_binding(origin)
        rows = decode_signed_rows(raw, exact)
        metadata, proposals = propose_once(np, linprog, raw, charge, before, returned)
        if finite_vector(proposals["x87"], 87, charge):
            writer.event("PRIMAL_EXACT_ENTER", {"rows": 597, "dimension": 86})
            primal = primal_posterior(rows, proposals["x87"], exact, writer.primal_row)
            writer.save_primal_pages(primal)
            writer.event("PRIMAL_EXACT_RETURN", {"proved": primal["proved"]})
        else:
            writer.event("PRIMAL_UNAVAILABLE_OR_NONFINITE", {})
        if primal is not None and primal["proved"]:
            result = {"status": primal["status"], "proved": True, "kind": "exact finite separator"}
        elif finite_vector(proposals["marginals597"], 597, charge):
            writer.event("FIXED_SUPPORT_EXACT_ENTER", {"support_cap": 87})
            dual = overlap_posterior(rows, proposals["marginals597"], exact, progress,
                                     writer.dual_row, writer.rref_pivot)
            writer.save_overlap_pages(dual)
            writer.event("FIXED_SUPPORT_EXACT_RETURN", {"proved": dual["proved"]})
            result = {"status": dual["status"], "proved": dual["proved"],
                      "kind": "exact overlap" if dual["proved"] else "unknown"}
        else:
            result["reason"] = "NO_COMPLETE_FINITE_MARGINALS_FOR_ONE_SUPPORT"
        result.update(numerical_summary=metadata, named_counters=dict(counters),
                      exact_arithmetic=exact.snapshot(), RREF_progress=progress,
                      no_additional_solver_or_support_search=True,
                      candidate_checkpoint_Actor_DP_training_calls=0)
        return result
    finally:
        writer.save_final_progress({"named_counters": dict(counters),
                                   "exact_arithmetic": exact.snapshot(),
                                   "RREF_progress": progress,
                                   "primal_report_completed": primal is not None,
                                   "dual_report_completed": dual is not None})

