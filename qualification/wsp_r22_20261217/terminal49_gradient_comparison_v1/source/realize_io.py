"""Sealed-policy target admission and unchanged original-law validation."""
from fractions import Fraction as F
import hashlib
import math
from pathlib import Path
import struct

def need(ok,message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read_target(protocol,io,core,common,check,emit,cost):
    target=protocol["target"];root=Path(target["directory"])
    def take(name,pin):
        rel=Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts,"bounded v2 target member")
        check()
        raw=io.read_bound(root/rel,pin,protocol["caps"]["input_file_bytes"])
        cost["target_v2_files_read"]+=1;cost["target_v2_bytes_read"]+=len(raw)
        emit("imported_v2/"+name,raw)
        return io.parse(raw)
    complete=take("COMPLETE.json",target["complete"])
    need(complete["results"]==target["result"] and complete["manifest"]==target["manifest"]
         and complete["status"]==target["required_status"],"stdout-bound v2 COMPLETE")
    manifest=take("MANIFEST.json",target["manifest"])
    need(manifest["files"]["RESULTS.json"]==target["result"]
         and manifest["stored_bytes"]==sum(p["bytes"] for p in manifest["files"].values()),
         "complete v2 evidence index")
    result=take("RESULTS.json",target["result"])
    need(result["source_lock"]==target["source_lock"] and result["protocol"]==target["protocol"]
         and result["status"]==target["required_status"]
         and result["counts"]==complete["counts"]
         and result["active_classes"]==target["active_classes"]
         and result["new_model_calls"]==0
         and result["weight_edit_executed"] is False
         and result["production_adoption"] is False
         and result["counts"]["independent_positive_policy_root_replays"]==64,
         "same completed abstract-policy job, no preexisting weight realization")
    analysis=result["policy_analysis"]
    need(analysis["proof"]==target["required_proof"]
         and analysis["development_gate"] is True
         and analysis["independent_original_gate_passed"] is True,
         "verified common-policy optimum target")
    mapping=analysis["witness"]
    need(type(mapping) is dict and len(mapping)==target["active_classes"],
         "all64 active target actions")
    actions={}
    for key,action in mapping.items():
        need(type(key) is str and key.isdigit() and str(int(key))==key
             and type(action) is int and action in target["allowed_target_actions"],
             "canonical original class ordinal and binary target")
        actions[int(key)]=action
    actions=dict(sorted(actions.items()))
    witness=take("private/JOINT_POLICY_WITNESS.json",
                 manifest["files"]["private/JOINT_POLICY_WITNESS.json"])
    full=witness["all_terminal_class_actions"]
    need(witness["kind"]=="ABSTRACT_COMMON_CB_POLICY_NOT_A_CHECKPOINT"
         and witness["new_model_calls"]==0
         and witness["inactive_classes_action"]==0
         and type(full) is list and len(full)==2298
         and identity(common.canonical(full))==witness["joint_policy_identity"],
         "v2 full witness exact identity; inactive STOP is only its completion")
    previous=-1;full_map={}
    for item in full:
        need(type(item) is list and len(item)==2
             and type(item[0]) is int and item[0]>previous
             and type(item[1]) is int and item[1] in (0,4,5),
             "ordered full terminal class/action map")
        previous=item[0];full_map[item[0]]=item[1]
    need(set(actions)<=set(full_map)
         and all(full_map[k]==v for k,v in actions.items())
         and all(v==0 for k,v in full_map.items() if k not in actions),
         "canonical inactive completion must not become a weight constraint")
    records=witness["records"]
    expected=[(w,l) for w in core.WORLDS for l in core.LAWS]
    need(type(records) is list and len(records)==64
         and [(r["world"],r["law"]) for r in records]==expected,
         "all64 independently validated target roots")
    need(witness["gate"]["development_gate"] is True
         and F(witness["gate"]["equal_weight64_mean_delta_exact"])==F(analysis["policy_optimum"]),
         "target positive exact objective")
    return {"actions":actions,"full_witness":witness,"analysis":analysis,
            "complete":complete,"manifest":manifest,"result":result,
            "active_assignment_identity":identity(common.canonical([[k,v] for k,v in actions.items()]))}

def source_root_view(result):
    """Exclude only counters/zero-occupancy row changes, never law or quality."""
    keys=("baseline_root_exact","candidate_root_exact","delta_primary_exact",
          "delta_fee_exact","expected_terminal_charge_exact",
          "unchanged_expected_stored_fee_exact","unchanged_expected_fee_eta_exact",
          "A_reward_roundoff_exact","candidate_reward_roundoff_exact",
          "A_risk","candidate_risk","risk_delta","root_CDF_FSD",
          "candidate_root_distribution","changed_reachable_T6_rows",
          "all_reachable_changed_terminal_components_FSD")
    return {k:result[k] for k in keys}

def attach_full_original_outputs(worlds,original,io,modules,cost,check):
    """Explicit extra reads of32 already admitted FORWARD roles, no new data."""
    common=modules["common"]
    pins=io.parse(original["vendor/INPUT_PINS.json"])["roles"]
    paths=io.parse(original["vendor/ROLE_PATHS.json"])
    for world in worlds:
        check();role=world["world"]+"/FORWARD"
        raw=io.read_bound(paths[role],pins[role],16*1024*1024)
        full=common.parse(raw)
        need(full["actions"]["A"]==world["old"]["actions"]["A"],
             "additional full output read agrees with original302 admission")
        n=len(world["states"])
        need(all(len(full[k]["A"])==n for k in
                 ("scores","returned_belief","returned_logit")),
             "complete original output vectors")
        world["old"]={"scores":{"A":full["scores"]["A"]},
                      "actions":{"A":full["actions"]["A"]},
                      "returned_belief":{"A":full["returned_belief"]["A"]},
                      "returned_logit":{"A":full["returned_logit"]["A"]}}
        cost["additional_existing_FORWARD_roles_read"]+=1
        cost["additional_existing_FORWARD_bytes_read"]+=len(raw)

def read_parent_again(original,io,modules,cost):
    pins=io.parse(original["vendor/INPUT_PINS.json"])["roles"]
    paths=io.parse(original["vendor/ROLE_PATHS.json"])
    raw=io.read_bound(paths["parent_gzip"],pins["parent_gzip"],16*1024*1024)
    cost["additional_existing_parent_gzip_reads"]+=1
    cost["additional_existing_parent_gzip_bytes"]+=len(raw)
    return modules["capture_io"].parent(raw,modules["projection"].PARENT,cost)

def original_branch(original,cb_protocol,io,modules,cost):
    pins=io.parse(original["vendor/PROJECTED_OUTPUT_PINS.json"])["files"]
    root=Path(cb_protocol["original_source"]["original_capture_directory"])
    name="private/projected_HEAD.f64"
    raw=io.read_bound(root/name,pins[name],65536)
    cost["existing_projected_head_reads"]+=1
    return raw,{"path":str(root/name),"pin":pins[name]}

def class_and_world_cache(classes,worlds):
    by_id={r["class_id"]:r for r in classes.records.values()}
    need(len(by_id)==4986,"complete original shared class cache")
    for w in worlds:
        need(len(w["class_ids"])==len(w["states"]),"world/class extent")
        w["hidden_words"]=b"".join(by_id[cid]["hidden"] for cid in w["class_ids"])
        need(len(w["hidden_words"])==384*len(w["states"]),"complete cached hidden word concatenation")
    return by_id

def old_row(world,index):
    old=world["old"]
    return {"q":old["scores"]["A"][index],
            "belief":old["returned_belief"]["A"][index],
            "logit":old["returned_logit"]["A"][index]}

def baseline_head_gate(np,original,worlds,by_id,core,modules,cost,check):
    """Reproduce all original cached p/z and route words before proposing."""
    parsed=core.parse_head(np,original)
    count=0;ledger=hashlib.sha256()
    for world in worlds:
        out3=[]
        for i,state in enumerate(world["states"]):
            if i%32==0:check()
            h=world["hidden_words"][i*384:(i+1)*384]
            cost["baseline_cached_hidden_4x48_rows_started"]+=1
            result=core.head_forward(np,parsed,h)
            cost["baseline_cached_hidden_4x48_rows_completed"]+=1
            record=by_id[world["class_ids"][i]]
            need(struct.pack("<2d",result["belief"],result["logit"])==record["pz"],
                 "actual original full4x48 p/z equals cached words")
            route=modules["route_t6"].route_t6(
                old_row(world,i),{"mode":"PROJECTED_BELIEF",**result},
                state["tick"],world["masks"][i])
            # Old io.load_worlds already compared these cached route words in full.
            out3.append(result["out4_words"][:24])
            ledger.update(result["out4_words"])
            ledger.update(struct.pack("<8d",*route["scores"],route["routed_belief"],route["routed_logit"]))
            count+=1
        world["original_other3_out_words"]=b"".join(out3)
    need(count==15066,"all original head rows before fitting")
    return {"rows":count,"full4_output_and_route_ledger_sha256":ledger.hexdigest(),
            "all_cached_p_z_words_equal":True,"new_first_layer_calls":0}

def candidate_forward_and_roots(np,raw,original,worlds,by_id,target,core,modules,cost,check):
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
    if mismatches:
        view.update(status="PHYSICAL_F64_TARGET_MISMATCH",original64_root_evaluations=0,
                    development_gate=None,records=None)
        return view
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
    for actual,expected in zip(records,target["full_witness"]["records"],strict=True):
        need((actual["world"],actual["law"])==(expected["world"],expected["law"])
             and source_root_view(actual["result"])==source_root_view(expected["result"]),
             "actual decoded policy has exact target whole law/risk/primary")
    gate=modules["objective"].summarize_primary(records)
    need(gate==target["full_witness"]["gate"] and gate["development_gate"] is True,
         "all original development gates and exact objective equal abstract optimum")
    view.update(status="ACTUAL_F64_WEIGHT_WITNESS_OF_EXACT_COMMON_POLICY_OPTIMUM",
                original64_root_evaluations=64,development_gate=gate,records=records,
                weight_global_optimality_claimed=False,
                optimality_scope="This weight witness attains the proven common-policy upper bound for fixed prefix/laws/cached CB states; no all-model or new-data claim.")
    return view
