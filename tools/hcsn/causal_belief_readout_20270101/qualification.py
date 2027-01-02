"""Existing strict 639 gate plus independent causal-state references."""
from fractions import Fraction
import importlib.util
from pathlib import Path
import numpy as np
import belief
import belief_reference
import local_memory
from projection import BASELINE, BUDGET_MARGIN, RADIUS, TAU, project_margin
from consumer import witness, write_json
from artifact_io import NumpyWithSplitArchives
from reference import bits, exact_score, rational, software_scores

PRIOR = BASELINE.parent / "terminal_projected_readout_20270101"
spec = importlib.util.spec_from_file_location("unchanged_terminal_replay", PRIOR / "driver.py")
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)
driver.np = NumpyWithSplitArchives()
require = driver.require


def auxiliary(observations, memory):
    weights, bounds, coordinates = belief.INITIAL, local_memory.INITIAL, 0
    for cursor, x in enumerate(observations):
        weights = belief.update(weights, int(x[0]), cursor)
        bounds, count, _ = local_memory.update(bounds, x, cursor, memory)
        coordinates += count
    match = local_memory.certified_response(bounds)
    require(belief_reference.compare_posterior(weights, observations[:, 0]), "exact normalized posterior differs")
    exact = belief_reference.local_matches(observations, memory.observations)
    require(match is None or match in exact, "uncertified memory inclusion")
    return weights, bounds, match, coordinates


def finite_stage(kernel, data, margin_report, inputs, output):
    p = data["LP_INPUT_ARRAYS"]
    features = np.vstack((p["all_terminal_features"], p["cold_terminal_h"]))
    native = np.r_[p["all_terminal_native_margin"], p["cold_native_margin"]]
    proposal = kernel.predict(features)
    memory = local_memory.Parameters.load(Path(__file__).with_name("MEMORY_PARAMETERS.npz"))
    auxiliary_rows = [auxiliary(x[:64], memory) for x in inputs]
    projected, reasons = [], []
    for margin, q, (weights, _, match, _) in zip(native, proposal, auxiliary_rows):
        response = 0 if match is None else memory.responses[match]
        value, reason = project_margin(margin, q, belief.decision(weights), response)
        projected.append(value)
        reasons.append(reason)
    projected = np.asarray(projected, dtype="<f8")
    indices = np.r_[0, p["selected_old_correct_indices"], 768]
    component, mismatches = [], []
    coefficients = witness(BASELINE / "frozen_inputs/EXACT_WITNESS_ARRAYS.npz")
    for i, (feature, label, bound) in enumerate(zip(data["h"], data["labels"], p["b"])):
        exact = exact_score(feature, coefficients)
        slack = int(label) * exact - Fraction(float(bound))
        error = abs(Fraction(float(proposal[indices[i]])) - exact)
        if bits(software_scores(feature, kernel.hi, kernel.lo)[1]) != bits(proposal[indices[i]]):
            mismatches.append(i)
        component.append(dict(row=i, error=rational(error), original_exact_slack=rational(slack),
                              precision_reserve_pass=slack > 0 and 4 * error <= slack))
    parent_strict = bool(np.all(native[indices[1:]] * data["labels"][1:] >= p["b"][1:]))
    proposal_strict, final_strict = margin_report(proposal[indices], data), margin_report(projected[indices], data)
    deltas = [Fraction(float(z)) - Fraction(float(m)) for z, m in zip(projected, native)]
    other_mse = sum((d * d for d in deltas[1:768]), Fraction(0)) / (767 * 65)
    cold_mse = deltas[768]**2 / 65
    budget = Fraction(130) * Fraction(RADIUS)**2 / (767 * 65)
    arithmetic = (Fraction(BUDGET_MARGIN) == Fraction(RADIUS) - Fraction(TAU)
                  and Fraction(TAU) >= Fraction(.020001) and np.float32(TAU).item() == TAU
                  and float(np.nextafter(np.float32(TAU), np.float32(-np.inf))) < .020001)
    matches = [i for i, row in enumerate(auxiliary_rows) if row[2] is not None]
    protected = p["selected_old_correct_indices"]
    retained = bool(np.all(projected[protected] == native[protected]) and projected[-1] == native[-1])
    positive_witness = bool(projected[44] > 0 and reasons[44] == "projected")
    qualified = (positive_witness and parent_strict and proposal_strict["strict_639"] and final_strict["strict_639"]
                 and arithmetic and not mismatches and matches == [0, 490] and retained
                 and all(row["precision_reserve_pass"] for row in component)
                 and all(abs(d) <= Fraction(RADIUS) for d in deltas)
                 and other_mse <= budget < Fraction(1, 10000) and cold_mse == 0)
    result = dict(qualified=qualified, positive_signal_atom_witness=positive_witness, parent_strict_retained_rows=parent_strict,
                  component_terminal_gate=proposal_strict, projected_terminal_gate=final_strict,
                  exact_budget_arithmetic=arithmetic, memory_match_old_indices=matches,
                  old637_and_cold_margins_retained=retained,
                  max_radius_exact=rational(max(abs(d) for d in deltas)),
                  exact_other767_mse=rational(other_mse), exact_cold_mse=rational(cold_mse),
                  exact_other767_mse_bound=rational(budget), target_nonterminal_change=0,
                  reason_counts={r: reasons.count(r) for r in sorted(set(reasons))},
                  accuracy=driver.accuracy(native[:768], projected[:768], p["all_terminal_truth"]),
                  software_bit_mismatches=mismatches, model_calls=0, kernel_calls=1, kernel_rows=769,
                  candidate_belief_updates=769 * 64,
                  candidate_distance_coordinates=sum(row[3] for row in auxiliary_rows),
                  reference_counts=dict(belief_reference.CALLS))
    np.savez_compressed(output / "FINITE_POLICY_ARRAYS.npz", proposal=proposal,
                        projected=projected, parent_margin=native, constraint_indices=indices)
    write_json(output / "COMPONENT_REFERENCE_639.json", component)
    write_json(output / "FINITE_POLICY_RESULT.json", result)
    return result, dict(projected=projected, proposal=proposal), auxiliary_rows


def verify_actual_auxiliary(receipts, inputs, memory, finite_rows=None):
    require(len(receipts) == len(inputs), "actual query auxiliary receipt count")
    matched, peak_bits = [], 0
    for i, (receipt, trajectory) in enumerate(zip(receipts, inputs)):
        weights = tuple(int(v) for v in receipt["weights"])
        match = receipt["memory_parameter_index"]
        if finite_rows is None:
            require(belief_reference.compare_posterior(weights, trajectory[:64, 0]),
                    "actual/new independent normalized posterior differs")
        else:
            require(weights == finite_rows[i][0] and receipt["bounds"] == [list(p) for p in finite_rows[i][1]]
                    and match == finite_rows[i][2], "actual/frozen auxiliary state differs")
        exact = belief_reference.local_matches(trajectory[:64], memory.observations)
        require(match is None or match in exact, "actual local match fails independent exact distance")
        if match is not None:
            matched.append(dict(index=i, memory_parameter_index=match))
        difference, total = belief.signed_mass(weights)
        require(str(difference) == receipt["signed_mass"] and str(total) == receipt["total_mass"],
                "logged posterior arithmetic differs")
        peak_bits = max(peak_bits, *(v.bit_length() for v in weights))
    return dict(passed=True, queries=len(receipts), memory_matches=matched, peak_weight_bits=peak_bits,
                reference_counts=dict(belief_reference.CALLS))


def extra_refusals(model, prequery):
    from dataclasses import replace
    initial = model.initial()
    counts = driver.counters(model)
    signal = np.r_[1., np.zeros(31)]
    cases = [
        ("nonbinary_signal", np.zeros(32), initial, 1., "observation"),
        ("nonunit_observation_time", signal, initial, .5, "observation"),
        ("nonzero_query", signal, prequery, 1., "terminal_query"),
        ("corrupt_belief_zero", signal, replace(initial, weights=(0, 1, 1, 1, 1, 1)), 1., "observation"),
        ("corrupt_initial_memory", signal,
         replace(initial, memory_bounds=((.1, .1), (0., 0.))), 1., "observation"),
        ("boolean_elapsed", signal, initial, True, "observation"),
    ]
    results = []
    for name, x, state, elapsed, phase in cases:
        rejected = False
        try:
            model.step(x, state, elapsed=elapsed, phase=phase, clock_owner=model.contract.owner)
        except ValueError:
            rejected = True
        results.append(dict(name=name, rejected=rejected))
    require(driver.counters(model) == counts, "profile refusal invoked producer/readout")
    return results
