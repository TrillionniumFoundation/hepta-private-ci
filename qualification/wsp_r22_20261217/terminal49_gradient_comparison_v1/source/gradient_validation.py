"""Always evaluate the frozen gradient arm's complete64 old root laws.

This explicitly differs from the direct-realization validator's mismatch
early return. It does not alter that earlier source or completed evidence.
"""
import hashlib
import struct
from realize_io import need,old_row,source_root_view

def evaluate_fixed_candidate(np,raw,original,worlds,by_id,target,core,modules,cost,check):
    """Only actual private readback bytes reach this candidate validation."""
    core.verify_image(original,raw)
    parsed=core.parse_head(np,raw)
    actions={};row_actions={};mismatches=[];ledger=hashlib.sha256();rows=0
    prefix_rows=0;other3=0;inactive_actions={}
    active=target["actions"]
    for world in worlds:
        aa=[]
        for i,state in enumerate(world["states"]):
            if i%32==0:check()
            h=world["hidden_words"][i*384:(i+1)*384]
            cost["candidate_cached_hidden_4x48_rows_started"]+=1
            result=core.head_forward(np,parsed,h)
            cost["candidate_cached_hidden_4x48_rows_completed"]+=1
            need(result["out4_words"][:24]==world["original_other3_out_words"][i*24:(i+1)*24],
                 "other3 branch output words unchanged under full4x48")
            other3+=3
            route=modules["route_t6"].route_t6(
                old_row(world,i),{"mode":"PROJECTED_BELIEF",**result},
                state["tick"],world["masks"][i])
            if state["tick"]==6:
                cid=world["class_ids"][i]
                if cid in actions:need(actions[cid]==route["action"],"one actual shared action per CB class")
                actions[cid]=route["action"]
                if cid in active and route["action"]!=active[cid]:
                    mismatches.append([world["world"],i,cid,active[cid],route["action"]])
                if cid not in active:inactive_actions[cid]=route["action"]
            else:
                need(route["action"]==world["old"]["actions"]["A"][i]
                     and route["prefix_score_action_words_equal"] is True,
                     "entire original A prefix preserved")
                prefix_rows+=1
            aa.append(route["action"])
            ledger.update(result["out4_words"])
            ledger.update(struct.pack("<8d",*route["scores"],route["routed_belief"],route["routed_logit"]))
            rows+=1
        row_actions[world["world"]]=aa
    need(rows==15066 and len(actions)==2298 and set(active)<=set(actions),
         "complete actual cached head and terminal class coverage")
    view={"actual_cached_hidden_rows":rows,"actual_4x48_calls":rows,
          "unchanged_other_output_words_compared":other3,"prefix_rows_preserved":prefix_rows,
          "active_targets":len(active),"active_target_mismatch_rows":mismatches,
          "inactive_T6_classes":len(inactive_actions),
          "inactive_actual_actions_counts":{str(a):sum(v==a for v in inactive_actions.values()) for a in (0,4,5)},
          "inactive_STOP_completion_required":False,"word_ledger_sha256":ledger.hexdigest(),
          "matches_all_active_targets":not mismatches,
          "actual_all_terminal_class_actions":[[k,v] for k,v in sorted(actions.items())],
          "new_first_layer_calls":0,"new_encoder_calls":0}
    records=[]
    for w in worlds:
        for law in modules["input_binding"].LAWS:
            check();data=w["laws"][law]
            cost["candidate_original_root_replays_started"]+=1
            result=modules["terminal_substitution"].evaluate_T6_root(
                w["states"],w["masks"],data["occupancy"],data["posteriors"],
                data["rewards"],w["old"]["actions"]["A"],row_actions[w["world"]],
                data["baseline_root"],data["baseline_fee"],data["baseline_eta"],
                data["baseline_distribution"])
            cost["candidate_original_root_replays_completed"]+=1
            records.append({"mode":"PROJECTED_BELIEF","world":w["world"],"law":law,"result":result})
    need(len(records)==64,"all64 unchanged independent root evaluators")
    same_laws=all(
        (actual["world"],actual["law"])==(expected["world"],expected["law"])
        and source_root_view(actual["result"])==source_root_view(expected["result"])
        for actual,expected in zip(records,target["full_witness"]["records"],strict=True))
    gate=modules["objective"].summarize_primary(records)
    if not mismatches:
        need(same_laws and gate==target["full_witness"]["gate"]
             and gate["development_gate"] is True,
             "all matched targets imply the sealed full optimum laws and original gates")
    view.update(status="ACTUAL_F64_FIXED_CANDIDATE_DIAGNOSTIC",
                original64_root_evaluations=64,development_gate=gate,records=records,
                exact_target_whole_laws_equal=same_laws,
                realizes_common_policy_optimum=(not mismatches and same_laws),
                weight_global_optimality_claimed=False,
                quality_used_for_candidate_selection=False,
                scope="Fixed gradient candidate after prescribed optimization; all64 original roots evaluated even if active targets mismatch. Old development data only.")
    return view
