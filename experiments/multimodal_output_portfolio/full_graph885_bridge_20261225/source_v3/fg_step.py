"""Full-coordinate proposals; a frozen absolute CE gate precedes NDU ranking."""
from dataclasses import dataclass
import math
from fg_engine import ModelFailure
from fg_parameters import MARGIN, STEPS, identity, proposals, snapshot

@dataclass
class StepResult:
    owner: object
    phase: str
    current: object
    selected: object
    trials: tuple

def step(engine, parameters, *, evaluate_projected_zero=False):
    # The phase is inferred from an actually evaluated current model.
    current = engine.assess(parameters)
    phase = "ndu" if current.ce >= engine.baseline_ce else "restoration"
    evaluated = engine.assess(parameters, gradient_kind="ndu" if phase == "ndu" else "external")
    if (evaluated.parameter_id != current.parameter_id
            or evaluated.ce != current.ce or evaluated.ndu != current.ndu):
        raise AssertionError("Repeated current assessment differs")
    candidates = proposals(parameters, evaluated.gradient)
    rows, eligible = [], []
    for i, candidate in enumerate(candidates):
        ident = identity(candidate)
        engine.store.capture(f"trial_parameters{engine.sequence:05d}_{i}", candidate)
        row = {"index": i, "step": STEPS[i], "parameter_id": ident,
               "eligible": False, "phase": phase}
        if ident == current.parameter_id and not evaluate_projected_zero:
            row.update(status="projected_zero_step", new_physical_evaluations=0)
        else:
            try:
                value = engine.assess(candidate)
                row.update(status="evaluated", ce=value.ce, ndu=value.ndu,
                           operation_ids=list(value.operation_ids))
                if phase == "restoration":
                    allowed = value.ce > current.ce + MARGIN
                    score = value.ce
                else:
                    allowed = value.ce >= engine.baseline_ce and value.ndu > current.ndu + MARGIN
                    score = value.ndu
                row["eligible"] = allowed
                if allowed:
                    eligible.append((score, i, value))
            except ModelFailure as error:
                row.update(status="model_rejected", error=str(error))
        engine.store.event("trial_decision", row)
        rows.append(row)
    winner = max(eligible, key=lambda item: (item[0], -item[1]))[2] if eligible else current
    result = StepResult(engine, phase, current, winner, tuple(rows))
    engine.store.capture(f"step_result{engine.sequence:05d}",
        {"phase": phase, "current_id": current.parameter_id,
         "selected_id": winner.parameter_id, "selected_parameters": winner.parameters,
         "selected_ce": winner.ce, "selected_ndu": winner.ndu, "trials": rows})
    engine.check()
    return result

def fit(engine, parameters, *, iterations=16):
    if type(iterations) is not int or iterations != 16:
        raise ValueError("Exactly sixteen predeclared iteration opportunities")
    current, history = snapshot(parameters), []
    for i in range(iterations):
        result = step(engine, current)
        changed = result.selected.parameter_id != result.current.parameter_id
        history.append({"iteration": i + 1, "phase": result.phase,
                        "accepted": changed, "before": result.current.parameter_id,
                        "after": result.selected.parameter_id,
                        "ce": result.selected.ce, "ndu": result.selected.ndu})
        current = snapshot(result.selected.parameters)
        engine.store.capture(f"iteration{i+1:02d}_checkpoint",
                             {"parameters": current, "history": list(history)})
        if not changed:
            break
    engine.check()
    return current, tuple(history)

def choose_on_selection(engine, candidates):
    """Candidate0 is the separate fixed baseline, not the current dynamic root."""
    if not 1 <= len(candidates) <= 3:
        raise ValueError("Fixed menu admits one to three dynamic snapshots")
    table = [{"index": 0, "kind": "fixed_emit3", "ce": engine.baseline_ce,
              "ndu": engine.baseline_ce, "eligible": True,
              "parameter_id": engine.baseline_id}]
    for i, candidate in enumerate(candidates, start=1):
        value = engine.assess(candidate)
        table.append({"index": i, "kind": "dynamic", "ce": value.ce, "ndu": value.ndu,
                      "eligible": value.ce >= engine.baseline_ce,
                      "parameter_id": value.parameter_id})
    selected = max((r for r in table if r["eligible"]), key=lambda r: (r["ndu"], -r["index"]))
    engine.store.capture(f"selection{engine.sequence:05d}",
                         {"table": table, "selected": selected,
                          "rule": "CE eligibility then NDU/index; no evaluation reselection"})
    return selected, tuple(table)
