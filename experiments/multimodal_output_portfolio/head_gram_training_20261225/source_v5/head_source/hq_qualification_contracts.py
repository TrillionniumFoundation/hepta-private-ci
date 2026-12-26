"""Pre-physics rejection matrix and pure two-phase selection semantics."""
import numpy as np
from hq_contracts import anchor, head, initial_head, shifted
from hq_physics import emit, prepare
from hq_objective import evaluate
from hq_training import choose, phase


def refusals(owner, observed, query_cache, static_cache, initial_query, store, new_ledger):
    weight, bias = owner.model["head_w"], owner.model["head_b"]
    bad_weight = weight.copy(); bad_weight[0, 0] = np.nan
    bad_bias = bias.copy(); bad_bias[0] = np.nan
    changed_bias = bias.copy(); changed_bias[0] += .01
    other = anchor(dict(owner.model), owner.mean, owner.prior, owner.channel)
    missing = observed.copy(); missing[0, 1] = .1
    query = initial_head(owner, "query"); static = initial_head(owner, "static")
    baseline = initial_head(owner, "baseline")
    cases = [
        ("kind", lambda ledger: head(owner, "other", weight, bias)),
        ("weight_shape", lambda ledger: head(owner, "query", weight.ravel(), bias)),
        ("weight_dtype", lambda ledger: head(owner, "query", weight.astype(np.float32), bias)),
        ("weight_nan", lambda ledger: head(owner, "query", bad_weight, bias)),
        ("weight_box", lambda ledger: head(owner, "query", np.full((8, 42), 1.01), bias)),
        ("bias_shape", lambda ledger: head(owner, "query", weight, bias[:41])),
        ("bias_dtype", lambda ledger: head(owner, "query", weight, bias.astype(np.float32))),
        ("bias_nan", lambda ledger: head(owner, "query", weight, bad_bias)),
        ("bias_box", lambda ledger: head(owner, "query", weight, np.full(42, 2.01))),
        ("baseline_substitution", lambda ledger: head(owner, "baseline", weight, changed_bias)),
        ("baseline_optimizer", lambda ledger: shifted(baseline, {"weight": weight, "bias": bias}, 0.)),
        ("query_to_static", lambda ledger: emit(static_cache, query, ledger)),
        ("static_to_query", lambda ledger: emit(query_cache, static, ledger)),
        ("same_bytes_other_owner", lambda ledger: emit(query_cache, initial_head(other, "query"), ledger)),
        ("unknown_physical_mode", lambda ledger: prepare(owner, "other", observed, request_id="bad", ledger=ledger)),
        ("score_api", lambda ledger: evaluate(initial_query.generation, object(), ledger)),
        ("missing_input", lambda ledger: prepare(owner, "static", missing, request_id="bad", ledger=ledger)),
        ("request_identity", lambda ledger: prepare(owner, "static", observed, request_id="", ledger=ledger)),
    ]
    records = []
    for label, operation in cases:
        local = new_ledger("reject_"+label)
        store.event("before_rejection", label=label)
        try:
            operation(local)
        except (ValueError, TypeError) as error:
            record = {"label": label, "type": type(error).__name__, "message": str(error),
                      "entered": local.entered.copy(), "completed": local.completed.copy()}
            store.event("refusal_returned_before_assert", record=record)
            if local.entered or local.completed:
                raise AssertionError("An admission refusal performed a physical operator")
            records.append(record)
        else:
            raise AssertionError("The fixed malformed request was admitted: "+label)
    return records


def selection_checks(store):
    def c(index, ce, ndu):
        return {"index": index, "external_ce": ce, "ndu": ndu}
    cases = [
        ("restore_ce_even_if_ndu_falls", .2, .5, .3, [c(0, .25, .1)], 0),
        ("restore_reject_ce_loss", .2, .5, .3, [c(0, .19, .9)], None),
        ("feasible_reject_constraint_loss", .4, .5, .3, [c(0, .29, .9)], None),
        ("feasible_improve_actual_ndu", .4, .5, .3, [c(0, .35, .6)], 0),
        ("feasible_ce_gain_is_not_ndu_gain", .4, .5, .3, [c(0, .5, .4)], None),
        ("fixed_index_tie", .4, .5, .3, [c(0, .35, .6), c(1, .35, .6)], 0),
    ]
    result = []
    for label, ce, ndu, threshold, candidates, expected in cases:
        actual = choose(ce, ndu, threshold, candidates)
        record = {"label": label, "phase_name": phase(ce, threshold), "current_ce": ce,
            "current_ndu": ndu, "hard_reference": threshold, "candidates": candidates,
            "actual_index": actual, "expected_index": expected}
        store.event("pure_selection_returned_before_assert", record=record)
        if actual != expected:
            raise AssertionError("The fixed two-phase selection contract differs")
        result.append(record)
    return result
