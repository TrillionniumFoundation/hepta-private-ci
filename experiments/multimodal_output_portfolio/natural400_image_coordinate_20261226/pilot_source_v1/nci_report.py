"""Current-word checks and actual hard gates; historical C is never replaced."""
from fractions import Fraction as Q
from hashlib import sha256
import numpy as np
from nhp_evaluate import _static_checks
from nhp_contract import point, word, INDICES
from nci_contract import DELTA, RETURN_TOLERANCE
from image_coordinate_proposal import COORDINATES

def net_rewards(stage):
    rows = stage["scores"]["exact_hard_scores"][()]
    values = tuple(row["external_net_reward"] for row in rows)
    if len(values) != 8 or any(type(x) is not Q for x in values):
        raise TypeError("All eight actual exact net rewards")
    return values

def initial_report(stage, restored_C, selected_reference):
    baseline = restored_C["baseline"]
    tree, value = stage["tree"], stage["objective"]
    node = tree.nodes[()]
    ref_rows = selected_reference["scores"]["exact_hard_scores"][()]
    rows = stage["scores"]["exact_hard_scores"][()]
    old_emissions = selected_reference["emissions"][()]
    checks = _static_checks(stage)
    checks.update({
        "actual_selected_owner": tree.owner.identity == selected_reference["owner_identity"],
        "original_input_owner": tree.owner.input_weights.identity == baseline.input_owner_identity,
        "original_kernel": tree.kernel.source_id == baseline.kernel_identity,
        "original_observations": tuple(p.identity for p in tree.packets) == baseline.packet_identities,
        "all_original_C_state_words": all(getattr(node.state, name).tobytes() == array.tobytes()
            for name, array in restored_C["historical_root_state"].items()),
        "all_original_C_readout_words": node.readout_tape.output.tobytes() == baseline.readout_f64le,
        "all_selected_payload_bytes": all(new["payloads"] == old["payloads"]
            for new, old in zip(stage["emissions"][()], old_emissions)),
        "all_selected_exact_gross": tuple(x["gross_quality"] for x in rows)
            == tuple(x["gross_quality"] for x in ref_rows),
        "all_selected_exact_net": tuple(x["external_net_reward"] for x in rows)
            == tuple(x["external_net_reward"] for x in ref_rows),
        "all_selected_fees": tuple(x["fees"] for x in rows) == tuple(x["fees"] for x in ref_rows),
        "same_original_C_fee_law": tuple(x["fees"]["external_total_fee"] for x in rows)
            == restored_C["historical_fees"],
        "selected_CE_word_tolerance": abs(point(word(value.external_ce))
            - point(selected_reference["ce_word"])) <= RETURN_TOLERANCE,
        "selected_NDU_word_tolerance": abs(point(word(value.recursive_ndu))
            - point(selected_reference["ndu_word"])) <= RETURN_TOLERANCE,
        "historical_B_word_unchanged": selected_reference["historical_B_word"] == baseline.external_ce_f64le,
    })
    return {"passed": all(checks.values()), "checks": checks,
        "historical_C_owner": restored_C["owner"].identity,
        "starting_selected_owner": tree.owner.identity,
        "historical_B_word": baseline.external_ce_f64le,
        "original_selected_CE_word": selected_reference["ce_word"],
        "current_CE_word": word(value.external_ce),
        "current_NDU_word": word(value.recursive_ndu),
        "current_CE_exact_word_equal": word(value.external_ce) == selected_reference["ce_word"],
        "current_NDU_exact_word_equal": word(value.recursive_ndu) == selected_reference["ndu_word"],
        "current_net_rewards": net_rewards(stage),
        "original_historical_net_rewards": restored_C["historical_net"],
        "real_interval_gate_is_separate": True,
        "does_not_call_C_only_baseline_report_on_selected_owner": True}

def candidate_report(current, candidate, baseline, targets, owner_change, selected_score, coordinate, code):
    if (type(coordinate) is not int or coordinate not in COORDINATES
            or type(code) is not int or not 0 <= code <= 255
            or selected_score["code"] != code or len(selected_score["exact_rows"]) != 8):
        raise ValueError("Complete selected-coordinate/code score binding required")
    old_tree, new_tree = current["tree"], candidate["tree"]
    old_node, new_node = old_tree.nodes[()], new_tree.nodes[()]
    checks = _static_checks(candidate)
    checks.update({
        "only_selected_parameter_words": owner_change["passed"] and owner_change["coordinate"] == coordinate,
        "actual_positive_zero_weights": new_tree.owner.head_owner.weights[1][coordinate].tobytes() == bytes(128),
        "actual_bounded_bias": bool(np.isfinite(new_tree.owner.head_owner.biases[1][coordinate])
            and abs(new_tree.owner.head_owner.biases[1][coordinate]) <= 4),
        "same_input_tape": old_tree.input_tape.identity == new_tree.input_tape.identity,
        "same_kernel": old_tree.kernel.source_id == new_tree.kernel.source_id,
        "all_state_words_unchanged": all(a.tobytes() == b.tobytes()
            for a, b in zip(old_node.state.arrays(), new_node.state.arrays())),
        "all_readout_words_unchanged": old_node.readout_tape.output.tobytes() == new_node.readout_tape.output.tobytes(),
    })
    per_row = []
    old_scores = current["scores"]["exact_hard_scores"][()]
    new_scores = candidate["scores"]["exact_hard_scores"][()]
    for i, (old, new, old_score, new_score) in enumerate(zip(current["emissions"][()],
            candidate["emissions"][()], old_scores, new_scores)):
        same = True
        for mode in range(4):
            a, b = old["decoded"][mode][1], new["decoded"][mode][1]
            if mode == 1:
                same = same and len(a) == len(b) and all(x == y for j, (x, y) in enumerate(zip(a, b))
                                                        if j != coordinate)
            else:
                same = same and old["payloads"][mode] == new["payloads"][mode]
        predicted = selected_score["exact_rows"][i]
        actual_other = tuple(q for m, q in enumerate(new_score["quality"]["per_modality"]) if m != 1)
        matches = (new_score["quality"]["per_modality"][1] == predicted["image_q"]
            and actual_other == predicted["other_q"] and new_score["gross_quality"] == predicted["joint"]
            and new_score["fees"]["external_total_fee"] == predicted["fee"]
            and new_score["external_net_reward"] == predicted["net"])
        per_row.append({"row": i, "bank_index": INDICES[i], "coordinate": coordinate,
            "chosen_code": code, "actual_code": new["decoded"][1][1][coordinate],
            "target_code": targets[i][1][1][coordinate], "old_code": old["decoded"][1][1][coordinate],
            "integer_hits_selected_code": new["decoded"][1][1][coordinate] == code,
            "exact_prediction": predicted, "prediction_matches_actual": matches,
            "unselected_hard_outputs_unchanged": same,
            "input_mask_contains_coordinate": coordinate in old_tree.packets[i].memories[1].missing,
            "same_target_identity": old_score["target_identity"] == new_score["target_identity"],
            "same_observation_identity": old["observation_identity"] == new["observation_identity"],
            "original_gross": old_score["gross_quality"], "candidate_gross": new_score["gross_quality"],
            "candidate_quality": new_score["quality"],
            "original_fees": old_score["fees"], "candidate_fees": new_score["fees"],
            "row_regressed": new_score["gross_quality"] < old_score["gross_quality"]})
    checks["all_unselected_hard_outputs_unchanged"] = all(x["unselected_hard_outputs_unchanged"] for x in per_row)
    checks["all_input_masks_admit_coordinate"] = all(x["input_mask_contains_coordinate"] for x in per_row)
    checks["all_target_and_fee_identities_fixed"] = all(x["same_target_identity"]
        and x["same_observation_identity"] and x["original_fees"] == x["candidate_fees"] for x in per_row)
    old_ce = point(word(current["objective"].external_ce))
    new_ce = point(word(candidate["objective"].external_ce))
    tests = {"all_eight_integer_hits": all(x["integer_hits_selected_code"] for x in per_row),
             "all_eight_exact_prediction_matches": all(x["prediction_matches_actual"] for x in per_row),
             "returned_F64_CE_strictly_improves": new_ce - old_ce > DELTA,
             "returned_F64_CE_above_original_B": new_ce >= point(baseline.external_ce_f64le)}
    return {"invariants": checks, "invariants_passed": all(checks.values()),
        "hard_acceptance_tests": tests, "hard_passed": all(checks.values()) and all(tests.values()),
        "coordinate": coordinate, "code": code, "per_row": tuple(per_row),
        "current_CE_word": word(current["objective"].external_ce),
        "candidate_CE_word": word(candidate["objective"].external_ce),
        "historical_B_word": baseline.external_ce_f64le,
        "candidate_NDU_word": word(candidate["objective"].recursive_ndu),
        "F64_CE_gain": new_ce - old_ce,
        "current_actual_net": net_rewards(current), "candidate_actual_net": net_rewards(candidate),
        "per_row_Pareto_required": False, "true_interval_certificate_still_required": True,
        "dynamic_or_generalization_claimed": False}
