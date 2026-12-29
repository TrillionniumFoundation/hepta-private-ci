"""Independent robustness acceptance; complete hard quality must remain identical."""
from fractions import Fraction as Q
from hashlib import sha256
import numpy as np
from nhp_contract import INDICES, point, word, BASELINE_TOLERANCE
from nhp_evaluate import _static_checks
from nhp_owner import inventory
from nhp_result_base import plain
from npe_restore import prior_change
from nlm_problem import LABELS, CLASSES

def geometry(batch, baseline):
    batch.validate(); baseline.validate()
    checks={"train8":batch.split=="train" and batch.indices==INDICES,
        "same_packets":tuple(p.identity for p in batch.packets)==baseline.packet_identities,
        "fixed_j1_missing":all(1 in p.memories[0].missing for p in batch.packets)}
    return {"passed":all(checks.values()),"checks":checks,"position":1,
            "labels_fixed_from_accepted_shared8":LABELS,"label_or_position_search":False}

def features(owner, stage, baseline, binding, C_owner):
    tree=stage["tree"];tree.validate();node=tree.nodes[()]
    x=node.readout_tape.output;raw=x.tobytes(order="C")
    lineage=prior_change(C_owner,owner,1)
    words=tuple(tuple(float(v).hex() for v in row) for row in x)
    if (tree.owner is not owner or owner.identity!=binding["selected_owner"]
            or x.dtype!=np.dtype("<f8") or x.shape!=(8,16)
            or not np.all(np.isfinite(x)) or np.any(np.abs(x)>2)
            or raw!=baseline.readout_f64le or node.head_tape.features.tobytes()!=raw
            or sha256(raw).hexdigest()!=binding["feature_sha256"]
            or words!=tuple(tuple(row) for row in binding["feature_words"])
            or not lineage["passed"]):
        raise ValueError("Actual current readout/HeadTape must match all fixed original words")
    return {"feature_words":words,"feature_bytes":raw,"feature_sha256":sha256(raw).hexdigest(),
            "labels":LABELS,"C_to_current1598_only":lineage,"owner":owner.identity,
            "new_rank_inverse_or_label_search":False}

def current_report(stage, reference, baseline, binding):
    tree=stage["tree"];tree.validate()
    checks=_static_checks(stage)
    checks.update({"fixed_current_owner":tree.owner.identity==binding["selected_owner"],
        "complete17_words":plain(inventory(tree.owner))==binding["selected_parameters"],
        "same_feature_words":tree.nodes[()].readout_tape.output.tobytes()==baseline.readout_f64le,
        "same_historical_B":reference["historical_B_word"]==baseline.external_ce_f64le,
        "CE_saved_tolerance":abs(point(word(stage["objective"].external_ce))-point(reference["ce_word"]))<=BASELINE_TOLERANCE,
        "NDU_saved_tolerance":abs(point(word(stage["objective"].recursive_ndu))-point(reference["ndu_word"]))<=BASELINE_TOLERANCE,
        "actual_CE_B_floor":point(word(stage["objective"].external_ce))>=point(baseline.external_ce_f64le)})
    for i,(em,old,row,oldrow) in enumerate(zip(stage["emissions"][()],reference["emissions"][()],
            stage["scores"]["exact_hard_scores"][()],reference["scores"]["exact_hard_scores"][()])):
        checks["row%d_full4_payloads"%i]=em["payloads"]==old["payloads"]
        checks["row%d_all_exact_quality_fees"%i]=all(row[key]==oldrow[key] for key in
            ("quality","gross_quality","fees","external_net_reward","target_identity","observation_identity"))
        checks["row%d_fixed_label"%i]=em["payloads"][0][1]==LABELS[i]
        actual=tuple(float(x).hex() for x in tree.nodes[()].head_tape.outputs[0][i,1,33:127])
        checks["row%d_all94_actual_logits"%i]=actual==reference["original_actual_logits_words"][i]
    return {"passed":all(checks.values()),"checks":checks,"current_ce_word":word(stage["objective"].external_ce),
            "current_ndu_word":word(stage["objective"].recursive_ndu),
            "historical_B_word":baseline.external_ce_f64le,
            "original_actual_logit_words_required":True,"tolerance":BASELINE_TOLERANCE}

def actual_certificate_report(stage, cert):
    node=stage["tree"].nodes[()];rows=[]
    if cert["labels"]!=LABELS or len(cert["rows"])!=8:
        raise ValueError("Fixed certificate rows")
    for i,saved in enumerate(cert["rows"]):
        words=tuple(float(x).hex() for x in node.head_tape.outputs[0][i,1,33:127])
        actual=tuple(Q.from_float(float.fromhex(x)) for x in words)
        errors=tuple(abs(a-b) for a,b in zip(actual,saved["exact_logits94"]))
        bound=tuple(saved["RN_error_bounds94"])
        margin=min(actual[LABELS[i]-33]-x for j,x in enumerate(actual) if j!=LABELS[i]-33)
        rows.append({"row":i,"actual94_words":words,"absolute_errors":errors,"exact_logits94":saved["exact_logits94"],
                     "absolute_product_sums94":saved["absolute_product_sums94"],
                     "declared_RN_bounds":bound,"all94_within_RN_model":all(a<=b for a,b in zip(errors,bound)),
                     "actual_minimum_margin":margin,"strict_winner":margin>0})
    return {"passed":all(r["all94_within_RN_model"] and r["strict_winner"] for r in rows),
            "rows":tuple(rows),"logits_compared":752,
            "point_check_does_not_prove_BLAS_semantics_for_all_perturbations":True}

def candidate_report(current, candidate, baseline, change, current_cert, candidate_cert, dual):
    ot,nt=current["tree"],candidate["tree"];a,b=ot.nodes[()],nt.nodes[()]
    invariants=_static_checks(candidate)
    invariants.update({"only_authorized1598":change["passed"] and change["unselected_changed_words"]==0,
        "same_input":ot.input_tape.identity==nt.input_tape.identity,
        "same_kernel":ot.kernel.source_id==nt.kernel.source_id,
        "same_packets":tuple(p.identity for p in ot.packets)==tuple(p.identity for p in nt.packets)==baseline.packet_identities,
        "same_state_words":all(x.tobytes()==y.tobytes() for x,y in zip(a.state.arrays(),b.state.arrays())),
        "same_readout_words":a.readout_tape.output.tobytes()==b.readout_tape.output.tobytes()==baseline.readout_f64le})
    rows=[]
    for i,(em,new,oq,nq) in enumerate(zip(current["emissions"][()],candidate["emissions"][()],
            current["scores"]["exact_hard_scores"][()],candidate["scores"]["exact_hard_scores"][()])):
        equal=all(oq[key]==nq[key] for key in
                  ("quality","gross_quality","fees","external_net_reward","target_identity","observation_identity"))
        rows.append({"row":i,"bank_index":INDICES[i],"fixed_label":LABELS[i],
                     "current_payloads":em["payloads"],"candidate_payloads":new["payloads"],
                     "all4_payloads_identical":em["payloads"]==new["payloads"],
                     "all_quality_fees_identical":equal,"actual_label":new["payloads"][0][1],
                     "current_quality":oq["quality"],"candidate_quality":nq["quality"],
                     "current_net":oq["external_net_reward"],"candidate_net":nq["external_net_reward"],
                     "fees":nq["fees"],"current_fees":oq["fees"],
                     "current_target":oq["target_identity"],"candidate_target":nq["target_identity"],
                     "current_observation":oq["observation_identity"],"candidate_observation":nq["observation_identity"]})
    actual=actual_certificate_report(candidate,candidate_cert)
    oldce=word(current["objective"].external_ce);newce=word(candidate["objective"].external_ce)
    oldndu=word(current["objective"].recursive_ndu);newndu=word(candidate["objective"].recursive_ndu)
    upper=None;gap=None
    if dual.get("available"):
        upper=dual["upper_bound"];gap=upper-candidate_cert["minimum_exact_margin"]
        if gap<0:raise AssertionError("Exact feasible margin exceeds unconditional upper bound")
    tests={"all32_payloads_identical":all(r["all4_payloads_identical"] for r in rows),
        "all8_exact_quality_fee_net_identical":all(r["all_quality_fees_identical"] for r in rows),
        "all8_same_fixed_labels":all(r["actual_label"]==LABELS[i] for i,r in enumerate(rows)),
        "actual_CE_word_identical":newce==oldce,"actual_NDU_word_identical":newndu==oldndu,
        "actual_CE_above_fixed_B":point(newce)>=point(baseline.external_ce_f64le),
        "candidate_all_exact_RN_lower_bounds_positive":candidate_cert["all_pairs_positive"],
        "actual752_and_winners_pass":actual["passed"],
        "strict_certified_margin_improvement":candidate_cert["certified_margin_lower"]>current_cert["certified_margin_lower"],
        "strict_certified_closed_radius_improvement":candidate_cert["closed_half_radius"]>current_cert["closed_half_radius"]}
    return {"invariants":invariants,"invariants_passed":all(invariants.values()),
        "acceptance_tests":tests,"accepted":all(invariants.values()) and all(tests.values()),
        "per_row":tuple(rows),"actual_certificate_check":actual,
        "current_CE_word":oldce,"candidate_CE_word":newce,
        "current_NDU_word":oldndu,"candidate_NDU_word":newndu,
        "fixed_B_word":baseline.external_ce_f64le,
        "exact_quality_gain":Q(0) if tests["all8_exact_quality_fee_net_identical"] else None,
        "quality_gain_claim":False,"independent_robustness_profile":True,
        "conditional_RN_model_not_physical_reachability":True,
        "current_margin_lower":current_cert["certified_margin_lower"],
        "candidate_margin_lower":candidate_cert["certified_margin_lower"],
        "current_closed_radius":current_cert["closed_half_radius"],
        "candidate_closed_radius":candidate_cert["closed_half_radius"],
        "dual_upper":upper,"exact_candidate_to_upper_gap":gap,
        "gap_zero_only_if_exact":gap==0 if gap is not None else False,
        "optimizer_optimality_claim":False}
