"""New complete hard-codec decision; no soft or exact-real witness adoption."""
from fractions import Fraction as Q
from nhp_contract import INDICES,point,word,BASELINE_TOLERANCE,CE_IMPROVEMENT
from nhp_evaluate import _static_checks
from nhp_owner import inventory
from nhp_result_base import plain

def current_report(stage,reference,baseline,binding):
    tree=stage["tree"];tree.validate()
    checks=_static_checks(stage)
    checks.update({"original_selected_owner":tree.owner.identity==binding["selected_owner"],
        "all_original_selected_words":plain(inventory(tree.owner))==binding["selected_parameters"],
        "readout_matches_saved_C":tree.nodes[()].readout_tape.output.tobytes()==baseline.readout_f64le,
        "same_historical_B":reference["historical_B_word"]==baseline.external_ce_f64le,
        "CE_replay_tolerance":abs(point(word(stage["objective"].external_ce))-point(reference["ce_word"]))<=BASELINE_TOLERANCE,
        "NDU_replay_tolerance":abs(point(word(stage["objective"].recursive_ndu))-point(reference["ndu_word"]))<=BASELINE_TOLERANCE,
        "reported_current_CE_feasible":point(word(stage["objective"].external_ce))>=point(baseline.external_ce_f64le)})
    for i,(new,old,nq,oq) in enumerate(zip(stage["emissions"][()],reference["emissions"][()],
            stage["scores"]["exact_hard_scores"][()],reference["scores"]["exact_hard_scores"][()])):
        checks["row_%d_payload"%i]=new["payloads"]==old["payloads"]
        checks["row_%d_exact_scores"%i]=all(nq[k]==oq[k] for k in
            ("quality","gross_quality","fees","external_net_reward","target_identity"))
        checks["row_%d_current_code"%i]=new["payloads"][0][1]==105
    return {"passed":all(checks.values()),"checks":checks,
        "current_ce_word":word(stage["objective"].external_ce),
        "current_ndu_word":word(stage["objective"].recursive_ndu),
        "prior_ce_word":reference["ce_word"],"historical_B_word":baseline.external_ce_f64le,
        "feature_bytes_f64le":tree.nodes[()].readout_tape.output.tobytes(),
        "same_original_exposed_train8":True}

def candidate_report(current,candidate,baseline,change,labels,interval):
    oldtree,newtree=current["tree"],candidate["tree"]
    oldnode,newnode=oldtree.nodes[()],newtree.nodes[()]
    checks=_static_checks(candidate)
    checks.update({"only1598_selected_words":change["passed"],
        "same_input":oldtree.input_tape.identity==newtree.input_tape.identity,
        "same_kernel":oldtree.kernel.source_id==newtree.kernel.source_id,
        "same_ordered_packets":tuple(p.identity for p in oldtree.packets)==tuple(p.identity for p in newtree.packets)==baseline.packet_identities,
        "same_state_words":all(a.tobytes()==b.tobytes() for a,b in zip(oldnode.state.arrays(),newnode.state.arrays())),
        "same_readout_words":oldnode.readout_tape.output.tobytes()==newnode.readout_tape.output.tobytes()==baseline.readout_f64le})
    rows=[]
    for i,(old,new,oq,nq,pred,code) in enumerate(zip(current["emissions"][()],
            candidate["emissions"][()],current["scores"]["exact_hard_scores"][()],
            candidate["scores"]["exact_hard_scores"][()],labels["exact_rows"],labels["labels"])):
        before,after=old["payloads"][0],new["payloads"][0]
        unchanged=(len(before)==len(after) and
            all(a==b for j,(a,b) in enumerate(zip(before,after)) if j!=1) and
            old["payloads"][1:]==new["payloads"][1:])
        same=(oq["target_identity"]==nq["target_identity"] and
            oq["observation_identity"]==nq["observation_identity"] and oq["fees"]==nq["fees"])
        logits=tuple(Q.from_float(float(x)) for x in newnode.head_tape.outputs[0][i,1,33:127])
        margin=min(logits[code-33]-x for j,x in enumerate(logits) if j!=code-33)
        predicted=(after==pred["text_payload"] and
            nq["quality"]["per_modality"][0]==pred["text_q"] and
            nq["quality"]["per_modality"][1:]==pred["other_q"] and
            nq["gross_quality"]==pred["joint"] and
            nq["fees"]["external_total_fee"]==pred["fee"] and nq["external_net_reward"]==pred["net"])
        rows.append({"row":i,"bank_index":INDICES[i],"position":1,"desired_code":code,
            "original_text":before,"candidate_text":after,"exact_prediction":pred,
            "unselected_hard_outputs_unchanged":unchanged,"same_targets_and_fees":same,
            "observed_missing":1 in newtree.packets[i].memories[0].missing,
            "actual_text_prediction_matches":predicted,"actual_F64_logits_margin":margin,
            "actual_F64_logits_word_hex":tuple(float(x).hex() for x in newnode.head_tape.outputs[0][i,1,33:127]),
            "actual_strict_winner":margin>0,"candidate_quality":nq["quality"],
            "original_quality":oq["quality"],"candidate_gross":nq["gross_quality"],
            "original_gross":oq["gross_quality"],"candidate_net":nq["external_net_reward"],
            "original_net":oq["external_net_reward"],"candidate_fees":nq["fees"],
            "per_row_gross_nondecreasing":nq["gross_quality"]>=oq["gross_quality"]})
    for key in ("unselected_hard_outputs_unchanged","same_targets_and_fees","observed_missing"):
        checks["all8_"+key]=all(r[key] for r in rows)
    oldce=point(word(current["objective"].external_ce));newce=point(word(candidate["objective"].external_ce))
    B=point(baseline.external_ce_f64le)
    tests={"actual_all8_labels_and_quality":all(r["actual_text_prediction_matches"] for r in rows),
        "actual_all8_strict_logit_winners":all(r["actual_strict_winner"] for r in rows),
        "actual_all8_gross_nondecreasing":all(r["per_row_gross_nondecreasing"] for r in rows),
        "strict_complete8_F64_CE_gain":newce-oldce>CE_IMPROVEMENT,
        "fixed_B_F64_floor":newce>=B,
        "strict_complete8_F64_NDU_gain":point(word(candidate["objective"].recursive_ndu))-point(word(current["objective"].recursive_ndu))>CE_IMPROVEMENT,
        "strict_real_three_gate":interval["certified"] is True}
    return {"invariants":checks,"invariants_passed":all(checks.values()),
        "acceptance_tests":tests,"accepted":all(checks.values()) and all(tests.values()),
        "position":1,"labels":labels["labels"],"per_row":tuple(rows),
        "current_ce_word":word(current["objective"].external_ce),
        "candidate_ce_word":word(candidate["objective"].external_ce),
        "current_ndu_word":word(current["objective"].recursive_ndu),
        "candidate_ndu_word":word(candidate["objective"].recursive_ndu),
        "fixed_baseline_ce_word":baseline.external_ce_f64le,
        "candidate_CE_minus_current":newce-oldce,"candidate_CE_minus_B":newce-B,
        "strict_interval_gate":interval,"same_candidate_owner_static_evaluated":True,
        "no_dynamic_or_generalization_claim":True}
