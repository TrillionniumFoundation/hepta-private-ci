"""New bridge qualification only; never reruns the old 128-forward qualification."""
import math
import numpy as np
from fg_engine import Engine
from fg_parameters import SHAPES, admit, flatten, identity, unpack
from fg_retention import Store
from fg_step import step
from fg_inputs import save_inputs
from fg_control_cases import run_controls

def qualify(reference, external, output):
    store = Store(output, seconds=90.0, raw_cap=1 << 30)
    control_cases = run_controls(store)
    parameters, observed, mean, signal, provider = reference.support.fixture()
    save_inputs(store, parameters, observed, mean, signal, provider)
    store.capture("FIXTURE", {"parameters": parameters, "observed": observed,
                  "mean": mean, "signal": signal, "provider": provider})
    engine = Engine(reference, external, store, parameters, observed, mean, signal, provider)
    first_id = identity(parameters)
    good = {name: engine.assess(parameters, gradient_kind=name) for name in ("ndu", "external")}
    source = flatten(parameters)
    rows, offset = [], 0
    for block, shape in SHAPES.items():
        size = int(np.prod(shape))
        direction = np.zeros(885, dtype=np.float64)
        local = (np.arange(size, dtype=np.float64) % 7) - 3
        if np.linalg.norm(local) == 0:
            local[0] = 1
        local /= np.linalg.norm(local)
        direction[offset:offset + size] = local
        store.capture("DIRECTION_" + block, direction)
        for h in (2e-5, 7e-6):
            plus = engine.assess(unpack(source + h * direction))
            minus = engine.assess(unpack(source - h * direction))
            for kind in ("ndu", "external"):
                # Original pullbacks differentiate negative utility / negative CE.
                numeric = -((plus.ndu - minus.ndu) if kind == "ndu"
                            else (plus.ce - minus.ce)) / (2 * h)
                analytic = float(flatten(good[kind].gradient, gradient=True) @ direction)
                error = abs(analytic - numeric) / max(1.0, abs(analytic), abs(numeric))
                row = {"block": block, "objective": kind, "h": h,
                       "analytic": analytic, "numeric": numeric, "scaled_error": error}
                store.event("fd_return", row)
                rows.append(row)
                if not math.isfinite(error) or error > 2e-7:
                    raise AssertionError("Full-coordinate FD failed")
        offset += size
    omissions = []
    for block in ("encoder_w", "body", "driver_raw", "actor_w"):
        relevant = [r for r in rows if r["block"] == block]
        evidence = [{"objective": r["objective"], "h": r["h"],
                     "bad_error": abs(r["numeric"]) / max(1.0, abs(r["numeric"])),
                     "good_error": r["scaled_error"]} for r in relevant]
        store.capture("OMISSION_" + block, evidence)
        if not any(r["bad_error"] > max(10 * r["good_error"], 1e-10) for r in evidence):
            raise AssertionError("No saved FD witness for omitted " + block)
        omissions.append(block)
    outcome = step(engine, parameters)
    store.event("iteration_return", {"phase": outcome.phase,
             "trials": list(outcome.trials), "selected": outcome.selected.parameter_id})
    if (len(outcome.trials) != 3 or any(r["status"] != "evaluated" for r in outcome.trials)
            or engine.baseline_id != first_id or identity(parameters) != first_id):
        raise AssertionError("Complete candidate matrix or immutable baseline failed")
    bads = []
    bad = {k: v.copy() for k, v in parameters.items()}; del bad["head_b"]; bads.append(bad)
    bad = {k: v.copy() for k, v in parameters.items()}; bad["extra"] = np.zeros(1); bads.append(bad)
    for name, value in (("encoder_w", parameters["encoder_w"].astype("float32")),
                        ("head_b", np.zeros(41, dtype=np.float64)),
                        ("actor_b", np.full(3, 17.0)),
                        ("driver_raw", np.full((2, 5), np.nan))):
        bad = {k: v.copy() for k, v in parameters.items()}; bad[name] = value; bads.append(bad)
    for i, bad in enumerate(bads):
        store.capture(f"REFUSAL_INPUT_{i}", bad)
        try:
            admit(bad)
        except ValueError as error:
            store.event("refusal_return", {"index": i, "error": str(error)})
        else:
            raise AssertionError("Invalid parameter admission succeeded")
    full_forwards = sum(r["name"] == "forward" and r["status"] == "returned_and_retained"
                        for r in engine.calls)
    store.capture("ALL_OPERATION_RECORDS", engine.calls)
    totals = {}
    for row in engine.calls:
        for name, counts in row["counts"]["counts"].items():
            total = totals.setdefault(name, {key: 0 for key in counts})
            for key, value in counts.items():
                total[key] += value
    expected_calls = {"encoder_prepare": 44, "initial_state": 44,
                      "qvi_step": 13760, "qvi_reverse_segment": 60,
                      "initial_reverse": 3, "actor": 903}
    result = {"schema": "hepta.full-graph885.bridge-qualification.v1", "passed": None,
              "full_graphs": full_forwards, "fd_comparisons": len(rows),
              "pure_control_cases": control_cases, "pure_mock_assessments": 90,
              "block_omission_witnesses": omissions, "parameter_refusals": len(bads),
              "baseline_id": first_id, "baseline_ce": engine.baseline_ce,
              "selected_id": outcome.selected.parameter_id,
              "observed_operator_counts": totals, "expected_operator_calls": expected_calls,
              "new_contexts_claimed": False, "data_arrays_read": 0,
              "scientific_fit_iterations": 0, "qualification_training_steps": 1,
              "natural_codec_calls": 0, "native_hia_calls": 0}
    store.capture("RESULT_BEFORE_ASSERT", result)
    if any(totals[name]["attempted"] != count or totals[name]["completed"] != count
           for name, count in expected_calls.items()):
        raise AssertionError("Actual complete operator counts differ")
    if full_forwards != 43 or len(rows) != 36:
        raise AssertionError("Fixed bridge qualification count differs")
    result["passed"] = True
    store.capture("RESULT", result)
    store.event("qualification_passed", result)
    return result
