"""One new finite qualification; no optimizer updates and no old graph replay."""
import numpy as np
from hq_dependencies import Ledger
from hq_contracts import initial_head
from hq_physics import prepare, emit
from hq_objective import evaluate
from hq_anchor_io import derive_once
import hq_qualification_math as mathematics
import hq_qualification_semantics as semantics
import hq_qualification_contracts as contracts


def aggregate(ledgers):
    result = {"entered": {}, "completed": {}}
    for ledger in ledgers:
        for side in result:
            for kind, count in getattr(ledger, side).items():
                result[side][kind] = result[side].get(kind, 0) + count
    return result


def run(store, reference_root, reference_index, ledgers):
    def local(name):
        ledger = Ledger(store.child(name)); ledgers.append(ledger)
        return ledger
    (owner, observed, support, hard_reference), snapshot = derive_once(store, reference_root, reference_index)
    static_ledger = local("physical_static")
    static_cache = prepare(owner, "static", observed, request_id="head-static", ledger=static_ledger)
    query_cache = prepare(owner, "query", observed, request_id="head-query", ledger=local("physical_query"))
    baseline = evaluate(emit(static_cache, initial_head(owner, "baseline"), static_ledger), support, static_ledger)
    initial_static = evaluate(emit(static_cache, initial_head(owner, "static"), local("static_copy")),
                              support, local("static_copy_score"))
    initial_query = evaluate(emit(query_cache, initial_head(owner, "query"), local("query_copy")),
                             support, local("query_copy_score"))
    old = semantics.reference(initial_query, baseline, reference_root, reference_index, store)
    refused = contracts.refusals(owner, observed, query_cache, static_cache, initial_query, store, local)
    pure = contracts.selection_checks(store)
    math_result = mathematics.run(initial_query, initial_static, baseline, support, store, local)
    semantic = semantics.run(baseline, initial_query, initial_static, math_result.pop("centers"),
                            support, store, local, hard_reference)
    expected = {"encoder": 2, "prior_law": 2, "initial_state": 2, "qvi_step": 64,
        "fixed_controller": 1, "channel_law": 1, "head": 55, "terminal": 57,
        "implicit": 38, "implicit_reverse": 2, "terminal_reverse": 14, "head_reverse": 9}
    counts = aggregate(ledgers)
    store.event("qualification_counts_before_assert", counts=counts, expected=expected)
    if (counts["entered"] != expected or counts["completed"] != expected
            or len(refused) != 18 or len(pure) != 6 or len(math_result["comparisons"]) != 32
            or len(math_result["mixture_comparisons"]) != 16 or len(math_result["omissions"]) != 5):
        raise AssertionError("The fixed new head-only qualification matrix differs")
    if static_ledger.completed != {"encoder": 1, "prior_law": 1, "initial_state": 1,
                                   "qvi_step": 16, "head": 1, "terminal": 1}:
        raise AssertionError("The actual bare branch performed query work")
    return {"passed": True, "anchor": snapshot, "anchor_seal": owner.seal,
        "anchor_model_words": 847, "trainable_words_per_independent_head": 378,
        "counts": counts, "actual_abstract_enumeration_work": 356,
        "forward_tick_examples": 128, "physical_cache_builds": 2, "decoder_evaluations": 37,
        "hard_reference_ce": hard_reference, "derived_bare_ce": baseline.external_value,
        "derived_bare_initially_feasible": baseline.external_value >= hard_reference,
        "mathematics": math_result, "semantics": semantic, "legacy_word_comparison": old,
        "refusals": refused, "pure_selection_checks": pure,
        "new_training_updates": 0, "old_full_qualification_replays": 0,
        "confirmation517_reads": 0, "scope": "head-only finite wiring on reused exploratory contexts"}
