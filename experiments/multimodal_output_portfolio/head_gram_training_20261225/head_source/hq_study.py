"""Matched independent head learners on two explicitly reused development contexts."""
from hq_dependencies import Ledger
from hq_anchor_io import restore
from hq_contracts import initial_head
from hq_physics import emit, prepare
from hq_objective import evaluate
from hq_qualification import aggregate
from hq_qualification_semantics import law
from hq_training import train, select


def run(store, qualified_root, qualification, ledgers):
    def local(name):
        ledger = Ledger(store.child(name)); ledgers.append(ledger)
        return ledger
    owner, observed, support, hard_reference = restore(
        qualified_root/"data/ANCHOR.npz", qualification["anchor"])
    if owner.seal != qualification["anchor_seal"] or hard_reference != qualification["hard_reference_ce"]:
        raise ValueError("The exact qualified model and hard reference differ")
    static_ledger = local("static_preparation")
    static_cache = prepare(owner, "static", observed, request_id="train-static", ledger=static_ledger)
    baseline = evaluate(emit(static_cache, initial_head(owner, "baseline"), static_ledger), support, static_ledger)
    store.event("actual_bare_before_training", value=baseline.external_value,
        qualified_value=qualification["derived_bare_ce"], original_hard_ce=hard_reference,
        initially_feasible=baseline.external_value >= hard_reference)
    if baseline.external_value != qualification["derived_bare_ce"]:
        raise AssertionError("The unchanged bare branch differs from its qualified score")
    query_cache = prepare(owner, "query", observed, request_id="train-query", ledger=local("query_preparation"))
    query = train(query_cache, support, baseline, hard_reference, local("query_training"))
    static = train(static_cache, support, baseline, hard_reference, local("static_training"))
    menu = select(baseline, query, static, hard_reference, store.child("menu"))
    laws = {name: law(value, store, name) for name, value in (
        ("bare", baseline), ("query_initial", query["initial"]), ("query_trained", query["final"]),
        ("static_initial", static["initial"]), ("static_trained", static["final"]))}
    counts = aggregate(ledgers)
    query_ndu_steps = sum(row["phase_name"] == "ndu_feasible" for row in query["history"])
    expected = {"encoder": 2, "prior_law": 2, "initial_state": 2, "qvi_step": 64,
        "fixed_controller": 1, "channel_law": 1, "head": 148, "terminal": 148,
        "implicit": 98, "terminal_reverse": 48, "head_reverse": 32}
    if query_ndu_steps:
        expected["implicit_reverse"] = 2*query_ndu_steps
    store.event("training_counts_before_assert", expected=expected, counts=counts)
    if counts["entered"] != expected or counts["completed"] != expected:
        raise AssertionError("The complete matched training ledger differs")
    return {"passed": True, "role": "train", "anchor_seal": owner.seal,
        "anchor": qualification["anchor"], "hard_reference_ce": hard_reference,
        "derived_bare_ce": baseline.external_value, "counts": counts,
        "iterations_per_family": 16, "trials_per_iteration": 3, "trainable_words_per_family": 378,
        "query_history": query["history"], "static_history": static["history"],
        "query_ndu_iterations": query_ndu_steps,
        "query_accepted_updates": sum(row["accepted"] for row in query["history"]),
        "static_accepted_updates": sum(row["accepted"] for row in static["history"]),
        "static_ndu_iterations": sum(row["phase_name"] == "ndu_feasible" for row in static["history"]),
        "menu": menu, "laws": laws, "actual_abstract_enumeration_work": 728,
        "forward_tick_examples": 128, "decoder_evaluations": 99,
        "scope": "exploratory fitting/reporting on the same two previously exposed contexts",
        "confirmation517_reads": 0, "inference_fee_not_reduced_by_training_cache": True}
