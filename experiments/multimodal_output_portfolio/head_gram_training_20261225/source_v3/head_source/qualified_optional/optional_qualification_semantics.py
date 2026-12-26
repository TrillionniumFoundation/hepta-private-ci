"""Finite full-law, tariff, stop endpoint, input baseline and no-leak checks."""
import math
import numpy as np
from optional_dependencies import ETA, PRICE, ScoreSupport, driver
import optional_adjoint as reverse
import optional_objective as objective
import optional_static as static
from optional_qualification_math import ledger


def run(fixed, graph, evaluation, store, ledgers):
    p, _, observed, mean, prior, _, support = fixed
    atoms = objective.complete_atoms(evaluation)
    store.arrays("complete_gate_atoms_before_assert", {"atoms": atoms})
    masses = [math.fsum(atoms[atoms[:, 0] == row, 4]) for row in range(len(observed))]
    external = -math.log(math.fsum(float(row[4])*math.exp(-ETA*float(row[6])) for row in atoms)/len(observed))/ETA
    value = evaluation.policy("gate")
    paired = []
    for row in range(len(observed)):
        q = graph.query_probability[row]
        paired.extend(((1-q)*math.exp(-ETA*(evaluation.stop.value[row]-20*PRICE)),
                       q*math.exp(-ETA*evaluation.query.ndu_rows[row])))
    ndu = -math.log(math.fsum(paired)/len(observed))/ETA
    summary = {"atoms": len(atoms), "per_context_mass": masses,
               "independent_external_ce": external, "independent_ndu": ndu,
               "external_error": abs(external-value.external_value), "ndu_error": abs(ndu-value.ndu_value)}
    store.event("returned_complete_law_before_assert", **summary)
    if (len(atoms) != 180 or max(abs(mass-1) for mass in masses) > 3e-14
            or summary["external_error"] > 3e-14 or summary["ndu_error"] > 3e-14
            or set(atoms[:, 5]) != {20., 37.} or np.max(atoms[:, 5]) > 40):
        raise AssertionError("The complete action/event/target/token law or tariff differs")
    endpoint = evaluation.policy("fixed_query37")
    errors = [abs(endpoint.ndu_value-evaluation.query.ndu_value),
              abs(endpoint.external_value-evaluation.query.external_value)]
    shift = evaluation.policy("static_stop19").external_value-evaluation.policy("charged_stop20").external_value
    local = ledger(store, ledgers, "static_bypass")
    bypass = static.evaluate(p, observed, mean, prior, support, request_id="static-bypass", ledger=local)
    static_gradient = static.pullback(bypass, local)
    shared = ledger(store, ledgers, "shared_stop_reverse")
    shared_gradient = reverse.pullback(graph, evaluation, "external_ce", shared, mode="static_stop19")
    gap = max(float(np.max(np.abs(shared_gradient[0][name]-static_gradient[0][name]))) for name in p)
    input_gap = float(np.max(np.abs(shared_gradient[1]-static_gradient[1])))
    store.arrays("static_and_shared_input_vjp", {"static": static_gradient[1], "shared": shared_gradient[1]})
    endpoint_record = {"query_errors": errors, "charged_stop_fee_shift": shift,
        "bypass_value_error": abs(bypass.value-evaluation.policy("static_stop19").external_value),
        "same_full_parent": np.array_equal(bypass.parent.trace.state(16).flat(), graph.parent.trace.state(16).flat()),
        "same_head": np.array_equal(bypass.outputs, graph.stop_outputs),
        "same_normalized_prior": np.array_equal(bypass.parent.normalized_prior, graph.parent.normalized_prior),
        "parameter_gradient_gap": gap, "input_gradient_gap": input_gap,
        "baseline_input_gradient_norm": float(np.linalg.norm(static_gradient[1])),
        "static_entered": local.entered.copy(), "static_completed": local.completed.copy()}
    store.event("returned_endpoints_before_assert", **endpoint_record)
    expected = {"encoder": 1, "prior_law": 1, "initial_state": 1, "qvi_step": 16, "head": 1,
                "terminal": 1, "terminal_reverse": 1, "qvi_reverse": 1, "initial_reverse": 1}
    if (max(errors) > 3e-14 or abs(shift-PRICE) > 3e-14
            or endpoint_record["bypass_value_error"] > 3e-14
            or not all(endpoint_record[k] for k in ("same_full_parent", "same_head", "same_normalized_prior"))
            or gap > 3e-13 or input_gap > 3e-13 or local.entered != expected or local.completed != expected
            or any(np.any(shared_gradient[0][name]) for name in ("gate_w", "gate_b"))):
        raise AssertionError("Pure endpoints, exact bypass work or the nonconstant baseline VJP differs")
    target = ScoreSupport((2, 5, 8), 1-support.missing_images)
    target_ledger = ledger(store, ledgers, "target_only_scoring")
    graph_seal = graph.seal
    changed = objective.evaluate(graph, target, target_ledger)
    store.event("returned_target_perturbation_before_assert", graph_seal=graph.seal,
        original_value=value.external_value, changed_value=changed.policy("gate").external_value,
        calls=target_ledger.completed.copy())
    if graph.seal != graph_seal or target_ledger.completed != {"terminal": 3, "implicit": 2}:
        raise AssertionError("Target perturbation entered generation or gate computation")
    contrast_ledger = ledger(store, ledgers, "dummy_cubic_contrast")
    v = float(evaluation.stop.value[0])
    step = contrast_ledger.call("implicit", "dummy_stop", lambda: driver.implicit_bernoulli((v, v),
        graph.query.observation.laws[0].marginal(1),
        driver.coefficients_from_features(tuple(float(x) for x in graph.parent.features[0])),
        driver.ContinuationBox(-.35, 1.)))
    dummy_gap = abs(step.value-v)
    store.event("returned_dummy_stop_before_assert", terminal=v, dummy_value=step.value, gap=dummy_gap)
    if dummy_gap <= 1e-10:
        raise AssertionError("The dummy cubic fixture did not change the absorbing stop value")
    return {"law": summary, "endpoints": endpoint_record, "dummy_cubic_gap": dummy_gap,
            "target_values_never_entered_generation": True,
            "counterfactual_units_per_context": 57, "charged_paths": [20, 37], "bypass_units": 19}

