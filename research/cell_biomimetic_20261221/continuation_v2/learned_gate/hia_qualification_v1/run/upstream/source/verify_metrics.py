"""Independent reconstruction of every saved metric/cost field."""
import numpy as np
from verify_math import POLICIES,Q,V
def recompute_row(data,score,seed,ts,cs,family,n,k):
    name=POLICIES[k]; b=data["event"].shape[0]; t=n-1
    acts=data["actions"][:,:n,k]; truth=data["event"][:,:n]
    pv=data["pred_value"][:,t,k].astype(np.int64)
    tv=data["pred_value"][:,t,6].astype(np.int64)
    square=(pv-tv)**2
    ids=data["pred_provenance"][:,t,k]; target_ids=data["pred_provenance"][:,t,6]
    present=data["pred_valid"][:,t,k]; target_present=data["pred_valid"][:,t,6]
    correct=(ids==target_ids)&(present==target_present)
    r={"seed_index":seed,"train_seed":ts,"confirmation_seed":cs,"family":family,
       "horizon_events":n,"post_initial_event_count":n-1,
       "hold_suffix_true_hold_count":n-1 if family.startswith("hold_suffix") else None,
       "policy":name,"episodes":b}
    for slot,label in enumerate(("first","latest")):
        r[label+"_nmse"]=float(square[:,slot].sum()/(b*V))
        r[label+"_cue_id_correct_fraction"]=int(correct[:,slot].sum())/b
        r[label+"_payload_and_valid_correct_fraction"]=int(((pv[:,slot]==tv[:,slot])&(present[:,slot]==target_present[:,slot])).sum())/b
        r[label+"_valid_mismatch_fraction"]=int((present[:,slot]!=target_present[:,slot]).sum())/b
        r[label+"_initial_cue_id_retained_count"]=int(((ids[:,slot]==0)&present[:,slot]).sum())
    r["two_slot_mean_nmse"]=float(square.sum()/(2*b*V))
    if name=="history2_no_gate":
        acquired=None
        for i in range(3):
            for j in range(3): r[f"cm_{i}_{j}"]=None
        for key in ("gate_errors","false_write_given_hold","false_reset_given_hold",
                  "miss_write","miss_reset","episodes_any_gate_error",
                  "episodes_memory_wrong_with_gate_error"): r[key]=None
    else:
        cm=np.zeros((3,3),dtype=np.int64)
        for i in range(3):
            for j in range(3):
                cm[i,j]=np.count_nonzero((truth==i)&(acts==j)); r[f"cm_{i}_{j}"]=int(cm[i,j])
        rate=lambda num,den:float(num/den) if den else None
        r["gate_errors"]=int(cm.sum()-np.trace(cm))
        r["false_write_given_hold"]=rate(cm[0,1],cm[0].sum())
        r["false_reset_given_hold"]=rate(cm[0,2],cm[0].sum())
        r["miss_write"]=rate(cm[1,0]+cm[1,2],cm[1].sum())
        r["miss_reset"]=rate(cm[2,0]+cm[2,1],cm[2].sum())
        acquired=acts[:,0]==1; has_error=np.count_nonzero(acts!=truth,axis=1)>0
        r["episodes_any_gate_error"]=int(has_error.sum())
        r["episodes_memory_wrong_with_gate_error"]=int((has_error&~correct.all(axis=1)).sum())
    r["initial_write_recognized_count"]=int(acquired.sum()) if acquired is not None else None
    for slot,label in enumerate(("first","latest")):
        size=int(acquired.sum()) if acquired is not None else 0
        r[label+"_nmse_initial_correct_subgroup"]=float(square[acquired,slot].sum()/(size*V)) if size else None
        r[label+"_cue_id_correct_initial_correct_subgroup"]=int(correct[acquired,slot].sum())/size if size else None
    learned=name.startswith("learned_")
    certified=score["certified"][:,:n]; different=score["float_action"][:,:n]!=score["q_action"][:,:n]
    r["head_certified_observations"]=int(certified.sum()) if learned else None
    r["head_float_q24_disagreements"]=int(different.sum()) if learned else None
    r["head_certified_disagreements"]=int((different&certified).sum()) if learned else None
    r["head_low_q24_gap_observations"]=int((score["q_gap"][:,:n]<=Q//8).sum()) if learned else None
    if name=="learned_margin_hold_q24":
        base=score["q_action"][:,:n]
        r["margin_policy_changed_actions"]=int((acts!=base).sum())
        r["margin_policy_corrected_actions"]=int(((acts==truth)&(base!=truth)).sum())
        r["margin_policy_harmed_actions"]=int(((acts!=truth)&(base==truth)).sum())
    else:
        for key in ("margin_policy_changed_actions","margin_policy_corrected_actions",
                  "margin_policy_harmed_actions"): r[key]=None
    c={key:0 for key in ("update_calls","selected_hold","selected_write","selected_reset",
       "first_write_accepts","first_write_occupied_skips","first_value_assignments",
       "latest_value_assignments","first_flag_assignments","latest_flag_assignments",
       "latest_reset_microcommands","pair_reset_microcommands","audit_id_assignments",
       "trace_value_reads","trace_flag_reads")}
    c["update_calls"]=b*n; c["trace_value_reads"]=c["trace_flag_reads"]=2*b*n
    if name=="history2_no_gate":
        for key in ("first_value_assignments","latest_value_assignments",
                    "first_flag_assignments","latest_flag_assignments"): c[key]=b*n
        c["audit_id_assignments"]=2*b*n
    else:
        h,w,z=(int(np.count_nonzero(acts==a)) for a in range(3))
        eventid=data["pred_provenance"][:,:n,k,0]
        f=int(np.count_nonzero((acts==1)&(eventid==np.arange(n)[None,:])))
        c.update(selected_hold=h,selected_write=w,selected_reset=z,
            first_write_accepts=f,first_write_occupied_skips=w-f,
            first_value_assignments=f+z,latest_value_assignments=2*w+z,
            first_flag_assignments=f+z,latest_flag_assignments=2*w+z,
            latest_reset_microcommands=w,pair_reset_microcommands=2*z,
            audit_id_assignments=f+w+2*z)
    for key,value in c.items(): r["logical_"+key]=value
    for key in ("value","flag","audit_id"): r["logical_initial_"+key+"_assignments"]=2*b
    calls=b*n if learned or name=="fixed_centroid" else 0
    r.update(logical_gate_calls=calls,logical_score_dot_products=3*calls,
      logical_score_scalar_products=12*calls,logical_score_scalar_additions=12*calls,
      logical_argmax_comparisons=2*calls,
      logical_integer_output_divisions=3*b*n if name in ("learned_q24","learned_margin_hold_q24") else 0,
      logical_margin_threshold_comparisons=b*n if name=="learned_margin_hold_q24" else 0,
      logical_margin_sort_items=3*b*n if name=="learned_margin_hold_q24" else 0,
      gate_parameter_bytes_independent_deployment=120 if calls else 0,
      protected_numeric_slots=0 if name=="history2_no_gate" else 2,
      raw_history_numeric_slots=2 if name=="history2_no_gate" else 0,
      online_numeric_state_bytes=8,online_flag_bytes=2,
      audit_provenance_bytes_excluded_from_decision=8,
      actual_reference_online_state_array_bytes_per_episode=0 if name=="history2_no_gate" else 10,
      native_calls_actual=0,
      projected_hia_pair_checkpoint_bytes=None if name=="history2_no_gate" else 136)
    if name=="history2_no_gate":
        for key in ("projected_hia_microcommands_query_only_at_this_horizon",
            "projected_hia_optional_initial_reset_microcommands",
            "projected_hia_owner_macro_settlements_including_one_query",
            "projected_hia_owner_work_including_one_query"): r[key]=None
    else:
        native=c["first_write_accepts"]+2*c["selected_write"]+2*c["selected_reset"]+2*b
        r["projected_hia_microcommands_query_only_at_this_horizon"]=native
        r["projected_hia_optional_initial_reset_microcommands"]=2*b
        r["projected_hia_owner_macro_settlements_including_one_query"]=b*n+b
        r["projected_hia_owner_work_including_one_query"]=b*n+b+2*native
    return r
