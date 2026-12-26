"""Two actual static8 returns and exact hard modality/fee acceptance; no search."""
from fractions import Fraction as Q
from hashlib import sha256
from natural400_bank import Observations
from nhp_contract import INDICES, point, word, CE_IMPROVEMENT, BASELINE_TOLERANCE
from nhp_evaluate import _static_checks
from nmx_owner import IMAGE_ROWS, TEXT_OWNER, IMAGE_OWNER

def observations(batch, restored, baseline):
    if type(batch) is not Observations or type(restored) is not Observations:
        raise TypeError("Actual complete original train observations")
    batch.validate(); restored.validate(); baseline.validate()
    checks = {"train8": batch.split == "train" and batch.indices == INDICES,
        "same_identity": batch.identity == restored.identity == baseline.observations_identity,
        "same_packets": tuple(p.identity for p in batch.packets) == baseline.packet_identities,
        "same_embedding": batch.embedding.tobytes() == restored.embedding.tobytes(),
        "same_missing": batch.missing.tobytes() == restored.missing.tobytes(),
        "all_image_slots_missing": all(j in p.memories[1].missing for p in batch.packets for j in IMAGE_ROWS)}
    return {"passed": all(checks.values()), "checks": checks,
        "observations_identity": batch.identity, "bank_indices": INDICES,
        "selection_used_targets": False, "new_position_or_code_search": False}

def current_check(stage, reference, original_C, owner):
    tree, value = stage["tree"], stage["objective"]
    baseline = original_C["baseline"]; prior = reference["text"]
    checks = _static_checks(stage)
    checks.update({"actual_text_owner": tree.owner is owner and owner.identity == TEXT_OWNER,
        "same_original_C_input": owner.input_weights.identity == baseline.input_owner_identity,
        "same_original_C_readout": tree.nodes[()].readout_tape.output.tobytes() == baseline.readout_f64le,
        "same_original_C_state": all(a.tobytes() == original_C["C_root_state"][name].tobytes()
            for name,a in zip(("boundary","active","age","escape"), tree.nodes[()].state.arrays())),
        "fixed_B": baseline.external_ce_f64le == reference["historical_B_word"],
        "prior_CE_tolerance": abs(point(word(value.external_ce))-point(prior["ce_word"])) <= BASELINE_TOLERANCE,
        "prior_NDU_tolerance": abs(point(word(value.recursive_ndu))-point(prior["ndu_word"])) <= BASELINE_TOLERANCE})
    for i in range(8):
        now = stage["scores"]["exact_hard_scores"][()][i]
        old = prior["scores"]["exact_hard_scores"][()][i]
        checks["row_%d_hard_payloads" % i] = stage["emissions"][()][i]["payloads"] == prior["emissions"][()][i]["payloads"]
        checks["row_%d_exact_score" % i] = all(now[k] == old[k] for k in
            ("quality","gross_quality","fees","external_net_reward","target_identity","observation_identity"))
    return {"passed": all(checks.values()), "checks": checks,
        "actual_CE_word": word(value.external_ce), "original_CE_word": prior["ce_word"],
        "actual_NDU_word": word(value.recursive_ndu), "original_NDU_word": prior["ndu_word"],
        "CE_exact_word_equal": word(value.external_ce) == prior["ce_word"],
        "NDU_exact_word_equal": word(value.recursive_ndu) == prior["ndu_word"],
        "fixed_tolerance": BASELINE_TOLERANCE, "fixed_historical_B_word": baseline.external_ce_f64le}

def candidate_check(initial, candidate, references, original_C, materialized):
    old_tree, new_tree = initial["tree"], candidate["tree"]
    old_node, new_node = old_tree.nodes[()], new_tree.nodes[()]
    checks = _static_checks(candidate)
    checks.update({"materialized_owner": new_tree.owner is materialized["candidate"],
        "materialization_all_checks": materialized["passed"] and all(materialized["checks"].values()),
        "text_incumbent": old_tree.owner.identity == TEXT_OWNER,
        "image_donor": references["image"]["owner_identity"] == IMAGE_OWNER,
        "same_input_tape": old_tree.input_tape.identity == new_tree.input_tape.identity,
        "same_frozen_kernel": old_tree.kernel is new_tree.kernel and new_tree.kernel.source_id == original_C["baseline"].kernel_identity,
        "same_packets": tuple(p.identity for p in old_tree.packets) == tuple(p.identity for p in new_tree.packets)
            == original_C["baseline"].packet_identities,
        "same_all_state_words": all(a.tobytes() == b.tobytes() for a,b in zip(old_node.state.arrays(),new_node.state.arrays())),
        "same_complete_readout": old_node.readout_tape.output.tobytes() == new_node.readout_tape.output.tobytes()
            == original_C["baseline"].readout_f64le,
        "nonimage_head_output_words": all(old_node.head_tape.outputs[m].tobytes() == new_node.head_tape.outputs[m].tobytes()
            for m in (0,2,3)),
        "unselected_image_head_words": all(old_node.head_tape.outputs[1][:,j].tobytes() == new_node.head_tape.outputs[1][:,j].tobytes()
            for j in range(3072) if j not in IMAGE_ROWS)})
    per_row=[]
    for i, packet in enumerate(new_tree.packets):
        old, new = initial["emissions"][()][i], candidate["emissions"][()][i]
        donor = references["image"]["emissions"][()][i]
        a = initial["scores"]["exact_hard_scores"][()][i]
        b = candidate["scores"]["exact_hard_scores"][()][i]
        im = references["image"]["scores"]["exact_hard_scores"][()][i]
        c = original_C["C_original_hard_rows"][i]
        aq,bq,iq,cq=(x["quality"]["per_modality"] for x in (a,b,im,c))
        expected_quality=(aq[0],iq[1],aq[2],aq[3])
        row_checks={
            "same_packet": old["observation_identity"] == new["observation_identity"] == donor["observation_identity"] == packet.identity,
            "same_targets": a["target_identity"] == b["target_identity"] == im["target_identity"] == c["target_identity"],
            "same_fees": a["fees"] == b["fees"] == im["fees"] == c["fees"],
            "text_audio_video_bytes": all(new["payloads"][m] == old["payloads"][m] for m in (0,2,3)),
            "image_bytes_from_actual_donor": new["payloads"][1] == donor["payloads"][1],
            "unselected_image_hard_values": len(old["decoded"][1][1]) == len(new["decoded"][1][1]) == 3072 and all(
                x == y for j,(x,y) in enumerate(zip(old["decoded"][1][1],new["decoded"][1][1])) if j not in IMAGE_ROWS),
            "declared_image_slots_missing": all(j in packet.memories[1].missing for j in IMAGE_ROWS),
            "actual_quality_factorization": tuple(bq) == expected_quality,
            "text_C_rowwise_nondecrease": aq[0] >= cq[0],
            "text_other_modalities_equal_C": tuple(aq[1:]) == tuple(cq[1:]),
            "image_nonimage_modalities_equal_C": tuple(iq[m] for m in (0,2,3)) == tuple(cq[m] for m in (0,2,3)),
            "all_exact_joint_formulas": all(sum(q,Q())/8+min(q)/2 == r["gross_quality"] for q,r in ((aq,a),(bq,b),(iq,im),(cq,c))),
            "all_exact_fee_subtraction": all(r["gross_quality"]-r["fees"]["external_total_fee"] == r["external_net_reward"]
                for r in (a,b,im,c)),
            "combined_at_least_image_row": b["gross_quality"] >= im["gross_quality"]
                and b["external_net_reward"] >= im["external_net_reward"]}
        checks.update({"row_%d_%s" % (i,k):v for k,v in row_checks.items()})
        per_row.append({"row":i,"bank_index":INDICES[i],"checks":row_checks,
            "original_C_quality":c["quality"],"text_quality":a["quality"],
            "image_quality":im["quality"],"combined_quality":b["quality"],
            "text_gross":a["gross_quality"],"image_gross":im["gross_quality"],"combined_gross":b["gross_quality"],
            "text_net":a["external_net_reward"],"image_net":im["external_net_reward"],
            "combined_net":b["external_net_reward"],"fees":b["fees"],
            "combined_regresses_from_text_row":b["gross_quality"] < a["gross_quality"],
            "payload_sha256":tuple(sha256(raw).hexdigest() for raw in new["payloads"]),
            "target_identity":b["target_identity"],"observation_identity":packet.identity})
    oldce,newce=point(word(initial["objective"].external_ce)),point(word(candidate["objective"].external_ce))
    B=point(original_C["baseline"].external_ce_f64le)
    tests={"strict_all8_CE_improvement":newce-oldce>CE_IMPROVEMENT,
        "fixed_historical_B_word_floor":newce>=B}
    return {"invariants":checks,"invariants_passed":all(checks.values()),
        "acceptance_tests":tests,"F64_passed":all(checks.values()) and all(tests.values()),
        "text_CE_word":word(initial["objective"].external_ce),"combined_CE_word":word(candidate["objective"].external_ce),
        "text_NDU_word":word(initial["objective"].recursive_ndu),"combined_NDU_word":word(candidate["objective"].recursive_ndu),
        "fixed_historical_B_word":original_C["baseline"].external_ce_f64le,
        "combined_CE_minus_text":newce-oldce,"combined_CE_minus_B_word":newce-B,
        "delta":CE_IMPROVEMENT,"per_row":tuple(per_row),"text_rowwise_Pareto_requirement":False,
        "combined_ge_image_is_conditional_rowwise_proof":True,"independent_acceptance_implies_combined_ge_text":False,
        "real_interval_gate_still_required":True}
