"""Sixteen fixed paired iterations; every projected trial is evaluated and paid."""
import math
import numpy as np
from hq_contracts import arrays, check_anchor, initial_head, projected
from hq_physics import emit
from hq_objective import evaluate
from hq_reverse import pullback

ITERATIONS = 16
STEPS = (.5, .25, .125)
GAIN = 1e-12
MENU = ("derived_bare19", "query_initial37", "query_trained37", "static_initial19", "static_trained19")


def phase(current_ce, hard_reference):
    return "ndu_feasible" if current_ce >= hard_reference else "restore_external_ce"


def choose(current_ce, current_ndu, hard_reference, candidates):
    feasible = current_ce >= hard_reference
    key = "ndu" if feasible else "external_ce"
    valid = [x for x in candidates if not feasible or x["external_ce"] >= hard_reference]
    best = min(valid, key=lambda x: (-x[key], x["index"])) if valid else None
    old = current_ndu if feasible else current_ce
    return best["index"] if best is not None and best[key] - old > GAIN else None


def train(cache, support, baseline, hard_reference, ledger):
    if (baseline.generation.head.kind != "baseline"
            or baseline.generation.cache.anchor is not cache.anchor
            or type(hard_reference) is not float or not math.isfinite(hard_reference)):
        raise ValueError("Training needs the immutable bare branch and saved original hard CE")
    value = initial_head(cache.anchor, cache.mode)
    current = evaluate(emit(cache, value, ledger), support, ledger)
    initial, history, anchor_seal = current, [], cache.anchor.seal
    for iteration in range(ITERATIONS):
        state = phase(current.external_value, hard_reference)
        objective = "ndu" if state == "ndu_feasible" else "external_ce"
        gradient = pullback(current, objective, ledger)
        norm = float(np.sqrt(sum(np.sum(x*x) for x in gradient.values())))
        if not math.isfinite(norm):
            raise FloatingPointError("The projected direction norm is nonfinite")
        direction = {name: block/max(1., norm) for name, block in gradient.items()}
        ledger.sink.event("training_direction", iteration=iteration, phase_name=state,
            hard_reference_ce=hard_reference, actual_bare_ce=baseline.external_value,
            current_ce=current.external_value, current_ndu=current.ndu_value,
            gradient_norm=norm, head_seal=value.seal)
        candidates = []
        for index, step in enumerate(STEPS):
            trial = projected(value, direction, step)
            ledger.sink.arrays("trial_head_"+str(iteration)+"_"+str(index), arrays(trial))
            result = evaluate(emit(cache, trial, ledger), support, ledger)
            record = {"index": index, "step": step, "head_seal": trial.seal,
                      "external_ce": result.external_value, "ndu": result.ndu_value}
            ledger.sink.event("trial_returned_before_selection", iteration=iteration,
                              phase_name=state, trial=record)
            candidates.append((record, trial, result))
        selected = choose(current.external_value, current.ndu_value, hard_reference,
                          [x[0] for x in candidates])
        before = value.seal
        if selected is not None:
            _, value, current = candidates[selected]
        record = {"iteration": iteration, "phase_name": state, "old_head_seal": before,
            "selected_trial": selected, "accepted": selected is not None,
            "head_seal": value.seal, "external_ce": current.external_value,
            "ndu": current.ndu_value, "trials": [x[0] for x in candidates]}
        ledger.sink.arrays("accepted_state_"+str(iteration), arrays(value))
        ledger.sink.event("iteration_complete", record=record)
        history.append(record)
        check_anchor(cache.anchor)
        if cache.anchor.seal != anchor_seal:
            raise AssertionError("Training changed the frozen 847-word derived anchor")
    return {"initial": initial, "final": current, "history": history, "head": value}


def select(baseline, query_result, static_result, hard_reference, sink):
    candidates = (baseline, query_result["initial"], query_result["final"],
                  static_result["initial"], static_result["final"])
    records = [{"index": index, "name": MENU[index], "ndu": x.ndu_value,
        "external_ce": x.external_value, "feasible": x.external_value >= hard_reference,
        "head_seal": x.generation.head.seal,
        "path_units": 37 if x.generation.cache.mode == "query" else 19}
        for index, x in enumerate(candidates)]
    sink.event("complete_menu_before_selection", candidates=records, hard_reference_ce=hard_reference)
    feasible = [x for x in records if x["feasible"]]
    selected = min(feasible, key=lambda x: (-x["ndu"], x["index"])) if feasible else None
    sink.event("selection_sealed", selected=selected, candidate_count=5,
               evaluation_scope="two reused development contexts; no generalization claim")
    return {"selected": selected, "candidates": records, "hard_reference_ce": hard_reference,
            "status": "empirically_feasible_selected" if selected is not None else "no_feasible_candidate",
            "original_baseline_replaced": False}
