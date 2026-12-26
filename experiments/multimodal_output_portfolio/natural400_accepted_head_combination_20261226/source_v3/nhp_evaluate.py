"""Complete actual static outputs and fixed historical-C acceptance.

The scalar comparisons use the exact rational values represented by returned
F64 words. They are not enclosures of an ideal-real or whole-IEEE graph.
"""
from fractions import Fraction as Q
from hashlib import sha256
import numpy as np
import natural400_core as core
import natural400_terminal as terminal
import natural400_objective as objective
from nhp_contract import (ROW, MODE, OFFSET, INDICES, point, word, CE_IMPROVEMENT,
                          BASELINE_TOLERANCE, STATIC_CE_NDU_TOLERANCE)

def generate(meter, label, owner, batch, kernel):
    tree = core.forward(owner, batch.embedding, batch.packets, kernel, static=True)
    tree_capture = meter.keep(label+"_actual_tree", tree)
    emissions = core.emit_all(tree)
    emission_capture = meter.keep(label+"_complete_emissions", emissions)
    return {"tree": tree, "emissions": emissions, "tree_capture": tree_capture,
            "emission_capture": emission_capture}

def score(meter, label, stage, targets, adapter):
    tree = stage["tree"]
    scored = terminal.score_tree(tree, stage["emissions"], targets)
    score_capture = meter.keep(label+"_actual_hard_scores", scored)
    value = objective.evaluate_actual(tree, scored, adapter, retain_c0=meter.c0_retainer())
    objective_capture = meter.keep(label+"_actual_static_objective", value)
    return {**stage, "scores": scored, "objective": value,
            "score_capture": score_capture, "objective_capture": objective_capture}

def _static_checks(stage):
    tree, value = stage["tree"], stage["objective"]
    tree.validate(); objective._admit_objective(tree, value)
    return {"actual_scope": value.scope == objective.ACTUAL,
            "static_eight_complete": tree.static is True and len(tree.packets) == 8
                and set(tree.nodes) == {()} and set(stage["emissions"]) == {()}
                and len(stage["emissions"][()]) == 8,
            "no_implicit_or_physical_steps": value.metrics["c0_forward_batch_calls"] == 0
                and value.metrics["c0_scalar_forward_calls"] == 0
                and tree.ledger["qvi_tick_examples"] == 0
                and tree.ledger["innovation_kernel_examples"] == 0,
            "paid_static_fifteen": value.metrics["maximum_path_units"] == 15
                and value.metrics["mean_abstract_path_units"] == 15.0,
            "static_ce_ndu_consistent": abs(point(word(value.external_ce))
                - point(word(value.recursive_ndu))) <= STATIC_CE_NDU_TOLERANCE}

def baseline_report(stage, baseline):
    baseline.validate()
    tree, value = stage["tree"], stage["objective"]
    rows = stage["scores"]["exact_hard_scores"][()]
    payloads = tuple(tuple(sha256(raw).hexdigest() for raw in emitted["payloads"])
                     for emitted in stage["emissions"][()])
    actual_ce, actual_ndu = word(value.external_ce), word(value.recursive_ndu)
    checks = _static_checks(stage)
    checks.update({"original_owner": tree.owner.identity == baseline.owner_identity,
        "original_packets": tuple(p.identity for p in tree.packets) == baseline.packet_identities,
        "all_readout_words": tree.nodes[()].readout_tape.output.tobytes() == baseline.readout_f64le,
        "all_hard_payloads": payloads == baseline.payload_sha256,
        "all_exact_gross": tuple(r["gross_quality"] for r in rows) == baseline.gross_qualities,
        "external_ce_within_predeclared_bound": abs(point(actual_ce)
            - point(baseline.external_ce_f64le)) <= BASELINE_TOLERANCE,
        "recursive_ndu_within_predeclared_bound": abs(point(actual_ndu)
            - point(baseline.recursive_ndu_f64le)) <= BASELINE_TOLERANCE})
    return {"checks": checks, "passed": all(checks.values()),
            "original_external_ce_word": baseline.external_ce_f64le,
            "actual_external_ce_word": actual_ce,
            "original_recursive_ndu_word": baseline.recursive_ndu_f64le,
            "actual_recursive_ndu_word": actual_ndu,
            "external_ce_exact_word_equal": actual_ce == baseline.external_ce_f64le,
            "recursive_ndu_exact_word_equal": actual_ndu == baseline.recursive_ndu_f64le,
            "external_ce_difference": point(actual_ce)-point(baseline.external_ce_f64le),
            "recursive_ndu_difference": point(actual_ndu)-point(baseline.recursive_ndu_f64le),
            "fixed_historical_baseline_not_replaced": True,
            "actual_payload_hashes": payloads}

def candidate_report(initial, candidate, baseline, targets, owner_change, chosen_score, chosen_code):
    old_tree, new_tree = initial["tree"], candidate["tree"]
    old_node, new_node = old_tree.nodes[()], new_tree.nodes[()]
    if (type(chosen_code) is not int or not 0 <= chosen_code <= 255
            or chosen_score["code"] != chosen_code
            or len(chosen_score["exact_rows"]) != 8):
        raise ValueError("Complete selected constant-code score identity required")
    checks = _static_checks(candidate)
    checks["only_selected_parameter_words"] = owner_change["passed"]
    checks["actual_constant_row_zero_weights"] = (
        new_tree.owner.head_owner.weights[MODE][OFFSET].tobytes() == bytes(16*8))
    checks["actual_bounded_bias"] = bool(
        np.isfinite(new_tree.owner.head_owner.biases[MODE][OFFSET])
        and abs(new_tree.owner.head_owner.biases[MODE][OFFSET]) <= 4)
    checks["full_same_input_tape"] = (old_tree.input_tape.identity == new_tree.input_tape.identity)
    checks["same_frozen_kernel"] = old_tree.kernel.source_id == new_tree.kernel.source_id
    checks["all_state_words_unchanged"] = all(a.tobytes() == b.tobytes() for a, b in
        zip(old_node.state.arrays(), new_node.state.arrays()))
    checks["all_real_readout_words_unchanged"] = (
        old_node.readout_tape.output.tobytes() == new_node.readout_tape.output.tobytes())
    per_row, unselected = [], True
    old_scores = initial["scores"]["exact_hard_scores"][()]
    new_scores = candidate["scores"]["exact_hard_scores"][()]
    for i, (old, new, old_score, new_score) in enumerate(zip(initial["emissions"][()],
                  candidate["emissions"][()], old_scores, new_scores)):
        same = True
        for mode in range(4):
            a, b = old["decoded"][mode][1], new["decoded"][mode][1]
            if mode == MODE:
                same = same and len(a) == len(b) and all(
                    x == y for j, (x, y) in enumerate(zip(a, b)) if j != OFFSET)
            else:
                same = same and old["payloads"][mode] == new["payloads"][mode]
        unselected = unselected and same
        predicted = chosen_score["exact_rows"][i]
        other_actual = tuple(q for mode, q in enumerate(new_score["quality"]["per_modality"])
                             if mode != MODE)
        prediction_matches = (new_score["quality"]["per_modality"][MODE] == predicted["image_q"]
            and other_actual == predicted["other_q"]
            and new_score["gross_quality"] == predicted["joint"]
            and new_score["fees"]["external_total_fee"] == predicted["fee"]
            and new_score["external_net_reward"] == predicted["net"])
        per_row.append({"row": i, "bank_index": INDICES[i],
            "chosen_code": chosen_code, "missing_from_observation":
                OFFSET in old_tree.packets[i].memories[MODE].missing,
            "selected_integer_equals_chosen": new["decoded"][MODE][1][OFFSET] == chosen_code,
            "exact_prediction": predicted,
            "exact_prediction_matches_actual": prediction_matches,
            "original_integer": old["decoded"][MODE][1][OFFSET],
            "candidate_integer": new["decoded"][MODE][1][OFFSET],
            "target_integer": targets[i][MODE][1][OFFSET],
            "unselected_hard_outputs_unchanged": same,
            "original_gross": old_score["gross_quality"],
            "candidate_gross": new_score["gross_quality"],
            "quality_regressed": new_score["gross_quality"] < old_score["gross_quality"],
            "original_quality": old_score["quality"], "candidate_quality": new_score["quality"],
            "original_fees": old_score["fees"], "candidate_fees": new_score["fees"],
            "same_target_identity": old_score["target_identity"] == new_score["target_identity"],
            "same_packet_identity": old["observation_identity"] == new["observation_identity"]})
    checks["all_other_hard_coordinates_unchanged"] = unselected
    checks["same_targets_and_fees"] = all(r["same_target_identity"] and r["same_packet_identity"]
                                        and r["original_fees"] == r["candidate_fees"] for r in per_row)
    old_ce = point(word(initial["objective"].external_ce))
    new_ce = point(word(candidate["objective"].external_ce))
    historical = point(baseline.external_ce_f64le)
    checks["all_eight_coordinates_are_missing"] = all(r["missing_from_observation"] for r in per_row)
    tests = {"all_eight_selected_integers_equal_chosen":
                all(r["selected_integer_equals_chosen"] for r in per_row),
             "all_eight_exact_prediction_matches":
                all(r["exact_prediction_matches_actual"] for r in per_row),
             "strict_complete_eight_ce_improvement": new_ce-old_ce > CE_IMPROVEMENT,
             "fixed_historical_ce_floor": new_ce >= historical}
    return {"invariants": checks, "invariants_passed": all(checks.values()),
            "acceptance_tests": tests, "accepted": all(checks.values()) and all(tests.values()),
            "chosen_code": chosen_code,
            "initial_ce_word": word(initial["objective"].external_ce),
            "candidate_ce_word": word(candidate["objective"].external_ce),
            "fixed_baseline_ce_word": baseline.external_ce_f64le,
            "initial_ndu_word": word(initial["objective"].recursive_ndu),
            "candidate_ndu_word": word(candidate["objective"].recursive_ndu),
            "candidate_ce_minus_initial": new_ce-old_ce,
            "candidate_ce_minus_historical": new_ce-historical, "per_row": tuple(per_row),
            "per_row_pareto_requirement": False, "reported_F64_gate_not_real_enclosure": True,
            "candidate_role": "same_candidate_owner_actual_static15",
            "dynamic_ndu_or_query_advantage_claimed": False,
            "ideal_real_constant_argmin_claimed": False}
