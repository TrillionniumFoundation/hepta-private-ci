"""Actual same-owner full8 text/CE acceptance, distinct from F64 proposal."""
from fractions import Fraction as Q
import numpy as np
from nhp_contract import INDICES, point, word, CE_IMPROVEMENT
from nhp_evaluate import _static_checks

def candidate_report(initial,candidate,baseline,geometry,owner_change,selected,interval):
    old_tree,new_tree=initial["tree"],candidate["tree"]
    old_node,new_node=old_tree.nodes[()],new_tree.nodes[()]
    position=geometry["position"];code=selected["code"]
    if type(selected["exact_rows"]) is not tuple or len(selected["exact_rows"])!=8:
        raise ValueError("Complete chosen exact cohort")
    checks=_static_checks(candidate)
    checks.update({"only_selected1598_parameter_words":owner_change["passed"],
      "full_same_input_tape":old_tree.input_tape.identity==new_tree.input_tape.identity,
      "same_frozen_kernel":old_tree.kernel.source_id==new_tree.kernel.source_id,
      "all_state_words_unchanged":all(a.tobytes()==b.tobytes() for a,b in
                                    zip(old_node.state.arrays(),new_node.state.arrays())),
      "all_readout_words_unchanged":old_node.readout_tape.output.tobytes()==new_node.readout_tape.output.tobytes()})
    if code is not None:
        indices=[position*257+a for a in range(33,127)]
        checks["actual_constant_head_words"]=(
            new_tree.owner.head_owner.weights[0][indices,:].tobytes()==bytes(94*16*8)
            and np.array_equal(new_tree.owner.head_owner.biases[0][indices],
                np.array([4.0 if a==code else -4.0 for a in range(33,127)],dtype="<f8")))
    else:checks["actual_incumbent_owner"]=new_tree.owner.identity==old_tree.owner.identity
    rows=[]
    for i,(old,new,oq,nq,pred) in enumerate(zip(initial["emissions"][()],candidate["emissions"][()],
          initial["scores"]["exact_hard_scores"][()],candidate["scores"]["exact_hard_scores"][()],
          selected["exact_rows"])):
        oldraw,newraw=old["payloads"][0],new["payloads"][0]
        unselected=(len(oldraw)==len(newraw) and
          all(a==b for k,(a,b) in enumerate(zip(oldraw,newraw)) if k!=position) and
          all(old["payloads"][m]==new["payloads"][m] for m in (1,2,3)))
        same=(oq["target_identity"]==nq["target_identity"] and
              oq["observation_identity"]==nq["observation_identity"] and oq["fees"]==nq["fees"])
        prediction=(newraw==pred["text_payload"] and
          nq["quality"]["per_modality"][0]==pred["text_q"] and
          nq["quality"]["per_modality"][1:]==pred["other_q"] and
          nq["gross_quality"]==pred["joint"] and
          nq["fees"]["external_total_fee"]==pred["fee"] and
          nq["external_net_reward"]==pred["net"])
        rows.append({"row":i,"bank_index":INDICES[i],"position":position,"selected_code":code,
          "observed_missing":position in new_tree.packets[i].memories[0].missing,
          "unselected_hard_outputs_unchanged":unselected,"same_targets_and_fees":same,
          "actual_full_text_prediction_matches":prediction,
          "original_text":oldraw,"candidate_text":newraw,"exact_prediction":pred,
          "original_quality":oq["quality"],"candidate_quality":nq["quality"],
          "original_fees":oq["fees"],"candidate_fees":nq["fees"],
          "original_net":oq["external_net_reward"],"candidate_net":nq["external_net_reward"],
          "original_gross":oq["gross_quality"],"candidate_gross":nq["gross_quality"],
          "quality_regressed":nq["gross_quality"]<oq["gross_quality"]})
    checks["all8_other_outputs_fixed"]=all(r["unselected_hard_outputs_unchanged"] for r in rows)
    checks["all8_same_targets_and_fees"]=all(r["same_targets_and_fees"] for r in rows)
    checks["all8_input_missing"]=all(r["observed_missing"] for r in rows)
    oldce=point(word(initial["objective"].external_ce));newce=point(word(candidate["objective"].external_ce))
    baseline_ce=point(baseline.external_ce_f64le)
    tests={"actual_full8_text_and_exact_joint_prediction":all(r["actual_full_text_prediction_matches"] for r in rows),
      "strict_complete8_F64_CE_gain":newce-oldce>CE_IMPROVEMENT,
      "fixed_historical_B_F64_floor":newce>=baseline_ce,
      "strict_interval_gate_returned":interval.get("certified") is True}
    return {"invariants":checks,"invariants_passed":all(checks.values()),
      "acceptance_tests":tests,"accepted":all(checks.values()) and all(tests.values()),
      "position":position,"chosen_code":code,"per_row":tuple(rows),
      "initial_ce_word":word(initial["objective"].external_ce),
      "candidate_ce_word":word(candidate["objective"].external_ce),
      "fixed_baseline_ce_word":baseline.external_ce_f64le,
      "initial_ndu_word":word(initial["objective"].recursive_ndu),
      "candidate_ndu_word":word(candidate["objective"].recursive_ndu),
      "candidate_ce_minus_initial":newce-oldce,"candidate_ce_minus_historical":newce-baseline_ce,
      "strict_interval_gate":interval,"same_candidate_owner_static_evaluated":True,
      "per_row_pareto_required":False,"F64_ranking_is_not_real_argmin":True,
      "query_or_dynamic_advantage_claimed":False}
