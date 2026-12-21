"""Evaluation-only metrics and explicit cost units. Not imported by a policy."""
import numpy as np
from memory import COUNTER_NAMES
VAR_CODE=2048*2049/3
POLICIES=("learned_float","learned_q24","learned_margin_hold_q24",
          "fixed_centroid","always_hold","history2_no_gate","oracle_gate")
def nullable_ratio(n,d):
    return float(n/d) if d else None
def prefix_metrics(seed_index,train_seed,confirm_seed,family,n,policy,actions,
                   prediction,target,events,gate_output):
    b=events.shape[0]; t=n-1
    row={"seed_index":seed_index,"train_seed":train_seed,"confirmation_seed":confirm_seed,
         "family":family,"horizon_events":n,"post_initial_event_count":n-1,
         "hold_suffix_true_hold_count":n-1 if family.startswith("hold_suffix") else None,
         "policy":policy,"episodes":b}
    pv=prediction["value"][:,t,:].astype(np.float64)
    tv=target["value"][:,t,:].astype(np.float64)
    error=(pv-tv)**2/VAR_CODE
    id_equal=(prediction["provenance"][:,t,:]==target["provenance"][:,t,:])
    flag_equal=(prediction["valid"][:,t,:]==target["valid"][:,t,:])
    id_correct=id_equal&flag_equal
    for slot,name in enumerate(("first","latest")):
        row[name+"_nmse"]=float(error[:,slot].mean())
        row[name+"_cue_id_correct_fraction"]=float(id_correct[:,slot].mean())
        row[name+"_payload_and_valid_correct_fraction"]=float(
            ((pv[:,slot]==tv[:,slot])&flag_equal[:,slot]).mean())
        row[name+"_valid_mismatch_fraction"]=float((~flag_equal[:,slot]).mean())
        row[name+"_initial_cue_id_retained_count"]=int(
            ((prediction["provenance"][:,t,slot]==0)&prediction["valid"][:,t,slot]).sum())
    row["two_slot_mean_nmse"]=float(error.mean())
    if policy=="history2_no_gate":
        acquired=None; wrong=None
        for i in range(3):
            for j in range(3): row[f"cm_{i}_{j}"]=None
        for name in ("gate_errors","false_write_given_hold","false_reset_given_hold",
                     "miss_write","miss_reset","episodes_any_gate_error",
                     "episodes_memory_wrong_with_gate_error"):
            row[name]=None
    else:
        a=actions[:,:n]; e=events[:,:n]
        cm=np.bincount((3*e+a).ravel(),minlength=9).reshape(3,3)
        for i in range(3):
            for j in range(3): row[f"cm_{i}_{j}"]=int(cm[i,j])
        row["gate_errors"]=int((a!=e).sum())
        row["false_write_given_hold"]=nullable_ratio(cm[0,1],cm[0].sum())
        row["false_reset_given_hold"]=nullable_ratio(cm[0,2],cm[0].sum())
        row["miss_write"]=nullable_ratio(cm[1,0]+cm[1,2],cm[1].sum())
        row["miss_reset"]=nullable_ratio(cm[2,0]+cm[2,1],cm[2].sum())
        acquired=actions[:,0]==1
        wrong=np.any(a!=e,axis=1)
        row["episodes_any_gate_error"]=int(wrong.sum())
        row["episodes_memory_wrong_with_gate_error"]=int((wrong&~id_correct.all(axis=1)).sum())
    row["initial_write_recognized_count"]=int(acquired.sum()) if acquired is not None else None
    for slot,name in enumerate(("first","latest")):
        row[name+"_nmse_initial_correct_subgroup"]=(
            float(error[acquired,slot].mean()) if acquired is not None and acquired.any() else None)
        row[name+"_cue_id_correct_initial_correct_subgroup"]=(
            float(id_correct[acquired,slot].mean()) if acquired is not None and acquired.any() else None)
    learned=policy.startswith("learned_")
    cert=gate_output["certified"][:,:n]
    disag=gate_output["actions"]["learned_float"][:,:n]!=gate_output["actions"]["learned_q24"][:,:n]
    row["head_certified_observations"]=int(cert.sum()) if learned else None
    row["head_float_q24_disagreements"]=int(disag.sum()) if learned else None
    row["head_certified_disagreements"]=int((cert&disag).sum()) if learned else None
    row["head_low_q24_gap_observations"]=int((gate_output["q24_gap"][:,:n]<=((1<<24)//8)).sum()) if learned else None
    if policy=="learned_margin_hold_q24":
        base=gate_output["actions"]["learned_q24"][:,:n]
        ours=actions[:,:n]; e=events[:,:n]
        row["margin_policy_changed_actions"]=int((ours!=base).sum())
        row["margin_policy_corrected_actions"]=int(((ours==e)&(base!=e)).sum())
        row["margin_policy_harmed_actions"]=int(((ours!=e)&(base==e)).sum())
    else:
        row["margin_policy_changed_actions"]=None
        row["margin_policy_corrected_actions"]=None
        row["margin_policy_harmed_actions"]=None
    c=prediction["counters"][:,t,:].sum(axis=0,dtype=np.int64)
    for k,name in enumerate(COUNTER_NAMES): row["logical_"+name]=int(c[k])
    row["logical_initial_value_assignments"]=2*b
    row["logical_initial_flag_assignments"]=2*b
    row["logical_initial_audit_id_assignments"]=2*b
    row["logical_gate_calls"]=b*n if learned or policy=="fixed_centroid" else 0
    row["logical_score_dot_products"]=3*row["logical_gate_calls"]
    row["logical_score_scalar_products"]=4*row["logical_score_dot_products"]
    row["logical_score_scalar_additions"]=4*row["logical_score_dot_products"]
    row["logical_argmax_comparisons"]=2*row["logical_gate_calls"]
    row["logical_integer_output_divisions"]=3*b*n if policy in ("learned_q24","learned_margin_hold_q24") else 0
    row["logical_margin_threshold_comparisons"]=b*n if policy=="learned_margin_hold_q24" else 0
    row["logical_margin_sort_items"]=3*b*n if policy=="learned_margin_hold_q24" else 0
    row["gate_parameter_bytes_independent_deployment"]=120 if learned or policy=="fixed_centroid" else 0
    row["protected_numeric_slots"]=0 if policy=="history2_no_gate" else 2
    row["raw_history_numeric_slots"]=2 if policy=="history2_no_gate" else 0
    row["online_numeric_state_bytes"]=8
    row["online_flag_bytes"]=2
    row["audit_provenance_bytes_excluded_from_decision"]=8
    row["actual_reference_online_state_array_bytes_per_episode"]=prediction["policy_state_array_bytes_per_episode"]
    row["native_calls_actual"]=0
    if policy=="history2_no_gate":
        row["projected_hia_pair_checkpoint_bytes"]=None
        row["projected_hia_microcommands_query_only_at_this_horizon"]=None
        row["projected_hia_optional_initial_reset_microcommands"]=None
        row["projected_hia_owner_macro_settlements_including_one_query"]=None
        row["projected_hia_owner_work_including_one_query"]=None
    else:
        # two width1 checkpoints: each 64-byte header +4-byte slot. Owner caches
        # presence. This excludes guard/transport/header validation work.
        row["projected_hia_pair_checkpoint_bytes"]=136
        first=int(c[COUNTER_NAMES.index("first_write_accepts")])
        writes=int(c[COUNTER_NAMES.index("selected_write")])
        resets=int(c[COUNTER_NAMES.index("selected_reset")])
        native=first+2*writes+2*resets+2*b
        row["projected_hia_microcommands_query_only_at_this_horizon"]=native
        row["projected_hia_optional_initial_reset_microcommands"]=2*b
        row["projected_hia_owner_macro_settlements_including_one_query"]=b*n+b
        row["projected_hia_owner_work_including_one_query"]=b*n+b+2*native
    return row

def primary_summary(rows):
    seeds=sorted({r["seed_index"] for r in rows})
    values=[]
    for seed in seeds:
        per={}
        for policy in ("learned_q24","fixed_centroid"):
            chosen=[r for r in rows if r["seed_index"]==seed and r["policy"]==policy
                    and r["horizon_events"]==512
                    and r["family"] in ("hold_suffix_iid","hold_suffix_shared")]
            if len(chosen)!=2:
                raise ValueError("nonempty exact primary contrast requires two conditions per policy/seed")
            per[policy]=float(np.mean([r["two_slot_mean_nmse"] for r in chosen]))
        values.append({"seed_index":seed,**per,"paired_difference":per["learned_q24"]-per["fixed_centroid"]})
    if len(values)!=8:
        raise ValueError("primary statistical unit must be eight paired seed sets")
    d=np.asarray([v["paired_difference"] for v in values])
    return {"estimand":"all episodes; N=512; equal mean of first/latest and iid/shared HOLD conditions",
       "comparison":"learned_q24 minus fixed_centroid; negative favors learned",
       "independent_units":8,"paired_seed_rows":values,
       "paired_difference_mean":float(d.mean()),"paired_difference_sd_ddof1":float(d.std(ddof=1)),
       "paired_difference_min":float(d.min()),"paired_difference_max":float(d.max()),
       "seeds_with_negative_difference":int((d<0).sum()),
       "no_test_selection":True,"no_generalization_or_RSI_claim":True}
