"""At most sixteen fixed development iterations; first no-accept iteration stops."""
import math
from fg_engine import Engine
from fg_inputs import restore_inputs
from fg_parameters import SHAPES, identity, snapshot
from fg_retention import Store
from fg_step import step

ITERATIONS = 16
TRIALS = 3

def train_steps(engine, initial):
    current, history, first, last = snapshot(initial), [], None, None
    for iteration in range(1, ITERATIONS + 1):
        # All three projected proposals are evaluated, including equal/zero proposals.
        result = step(engine, current, evaluate_projected_zero=True)
        if first is None:
            first = result.current
        last = result.selected
        record = {"iteration": iteration, "phase": result.phase,
            "accepted": last.parameter_id != result.current.parameter_id,
            "before": result.current.parameter_id, "after": last.parameter_id,
            "ce": last.ce, "ndu": last.ndu, "trials": list(result.trials)}
        engine.store.capture(f"ITERATION_{iteration:02d}", record)
        if (len(result.trials) != TRIALS or any(row["index"] != i for i, row in enumerate(result.trials))
                or any(row["status"] not in ("evaluated", "model_rejected") for row in result.trials)):
            raise AssertionError("Complete fixed proposal matrix required")
        history.append(record)
        current = snapshot(last.parameters)
        engine.store.capture(f"CHECKPOINT_{iteration:02d}", {"parameters": current,
            "parameter_id": identity(current), "iteration": iteration,
            "baseline_parameter_id": engine.baseline_id, "baseline_ce": engine.baseline_ce,
            "history": list(history), "optimizer": "full885 projected normalized loss gradient"})
        if not record["accepted"]:
            break
    engine.check()
    return first, last, tuple(history)

def select_development(engine, initial, final):
    if (initial.owner is not engine or final.owner is not engine
            or initial.parameter_id != engine.baseline_id):
        raise ValueError("Same-run retained initial and final assessments required")
    menu = [{"index": 0, "kind": "fixed_emit3", "parameter_id": engine.baseline_id,
             "ce": engine.baseline_ce, "ndu": engine.baseline_ce, "eligible": True},
            {"index": 1, "kind": "initial_dynamic", "parameter_id": initial.parameter_id,
             "ce": initial.ce, "ndu": initial.ndu, "eligible": initial.ce >= engine.baseline_ce},
            {"index": 2, "kind": "final_dynamic", "parameter_id": final.parameter_id,
             "ce": final.ce, "ndu": final.ndu, "eligible": final.ce >= engine.baseline_ce}]
    engine.store.capture("DEVELOPMENT_MENU_BEFORE_SELECTION", menu)
    chosen = max((row for row in menu if row["eligible"]), key=lambda row: (row["ndu"], -row["index"]))
    engine.store.capture("DEVELOPMENT_SELECTION", {"selected": chosen, "menu": menu,
        "rule": "CE eligibility + NDU/index", "heldout_claim": False,
        "new_model_calls_for_selection": 0, "selection_values": "same-run retained complete assessments"})
    return chosen, tuple(menu)

def run(reference, external, output, qualification_science, expected_baseline):
    store = Store(output, seconds=570.0, raw_cap=2 << 30)
    parameters, observed, mean, signal, provider = restore_inputs(
        qualification_science / "COHORT", reference)
    store.capture("RESTORED_INPUTS", {"parameters": parameters, "observed": observed,
        "mean": mean, "signal": signal, "offline_target_provider": provider})
    engine = Engine(reference, external, store, parameters, observed, mean, signal, provider)
    store.event("baseline_recomputed", {"actual": engine.baseline_ce, "qualified": expected_baseline,
        "baseline_parameter_id": engine.baseline_id})
    if engine.baseline_ce.hex() != float(expected_baseline).hex():
        raise AssertionError("Identical frozen Emit3 baseline words required")
    first, last, history = train_steps(engine, parameters)
    selected, menu = select_development(engine, first, last)
    store.capture("ALL_OPERATION_RECORDS", engine.calls)
    totals = {}
    for row in engine.calls:
        for name, counts in row["counts"]["counts"].items():
            result = totals.setdefault(name, {key: 0 for key in counts})
            for key, value in counts.items():
                result[key] += value
    forwards = [row for row in engine.calls if row["name"] == "forward"]
    reverses = [row for row in engine.calls if row["name"] in ("ndu_reverse", "external_reverse")]
    trial_rows = [row for item in history for row in item["trials"]]
    result = {"schema": "hepta.full885.fixed-development-training.v2", "passed": None,
        "coordinates": 885, "parameter_blocks": list(SHAPES), "contexts": 2,
        "iterations": len(history), "trials": len(trial_rows),
        "accepted_updates": sum(item["accepted"] for item in history),
        "restoration_iterations": sum(item["phase"] == "restoration" for item in history),
        "ndu_iterations": sum(item["phase"] == "ndu" for item in history),
        "evaluated_trials": sum(row["status"] == "evaluated" for row in trial_rows),
        "physical_rejected_trials": sum(row["status"] == "model_rejected" for row in trial_rows),
        "full_forward_attempts": len(forwards),
        "full_forward_returns": sum(row["status"] == "returned_and_retained" for row in forwards),
        "complete_reverse_returns": sum(row["status"] == "returned_and_retained" for row in reverses),
        "baseline_ce": engine.baseline_ce, "baseline_parameter_id": engine.baseline_id,
        "initial_dynamic_ce": first.ce, "initial_dynamic_ndu": first.ndu,
        "final_dynamic_ce": last.ce, "final_dynamic_ndu": last.ndu,
        "final_parameter_id": last.parameter_id, "selection": selected, "menu": menu,
        "observed_operator_counts": totals,
        "planned_complete_forward_units_per_context_per_graph": 394,
        "planned_maximum_forward_units_including_static": 63046,
        "completed_schedule_forward_unit_quote": 394 * 2 * len(forwards) + 6
            if all(row["status"] == "returned_and_retained" for row in forwards) else None,
        "stop_reason": "first_no_accepted_proposal" if not history[-1]["accepted"] else "sixteen_iteration_limit",
        "count_scope": "actual attempted/completed named Python operators; full returns precede validation",
        "reverse_cost": "actual operator counts separately reported; no invented reverse tariff",
        "deployment_work": "fixed Emit3=3; dynamic path=4+18*depth, cap40",
        "data_scope": "two previously exposed public synthetic development contexts",
        "heldout_or_generalization_claim": False, "confirmation517_reads": 0,
        "natural_codec_calls": 0, "native_hia_calls": 0,
        "old_16_or_32_model_replays": 0, "training_cost_is_deployment_cost": False}
    store.capture("TRAINING_RESULT_BEFORE_ASSERT", result)
    if (not 1 <= len(history) <= 16 or len(trial_rows) != 3 * len(history)
            or len(forwards) != 5 * len(history) or len(reverses) != len(history)
            or any(not item["accepted"] for item in history[:-1])
            or (len(history) < 16 and history[-1]["accepted"])
            or any(row["status"] != "returned_and_retained" for row in reverses)
            or identity(parameters) != engine.baseline_id
            or any(not math.isfinite(row[key]) for row in menu for key in ("ce", "ndu"))):
        raise AssertionError("Full fixed development schedule or independent baseline failed")
    if result["full_forward_returns"] == len(forwards):
        n = len(history)
        complete = {"encoder_prepare": 5*n + 1, "initial_state": 5*n + 1,
                    "qvi_step": 1600*n, "actor": 105*n, "innovation_kernel": 50*n,
                    "qvi_reverse_segment": 20*n, "initial_reverse": n}
        for name, count in complete.items():
            if totals[name]["attempted"] != count or totals[name]["completed"] != count:
                raise AssertionError("All-complete actual operator matrix differs")
    result["passed"] = True
    store.capture("RESULT", result)
    store.event("scientific_stage_passed", result)
    return result
