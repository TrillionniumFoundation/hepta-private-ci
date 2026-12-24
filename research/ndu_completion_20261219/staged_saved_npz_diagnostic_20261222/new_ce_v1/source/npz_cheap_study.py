"""Three preselected accepted trials only; a new diagnostic never reconstructs missing traces."""
import json
import struct
from pathlib import Path
from exact_cost import need
from npz_cheap_math import Arithmetic,Fold
from npz_cheap_rows import Work,volume,row

TRIALS=((7103,4),(8207,5),(9301,4))
CHECKS={"root_net_CE_strict_increase","mean_quality_nondecrease","mean_pixel_error_nonincrease",
        "actual_reference_Armijo_quarter","mean_path_MAC_nonincrease"}


def unique_json(raw):
    def pairs(items):
        answer={}
        for key,value in items:
            need(type(key) is str and key not in answer,"unique_new_diagnostic_JSON_key")
            answer[key]=value
        return answer
    def bad(word):raise ValueError("nonfinite_new_diagnostic_JSON:"+word)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)


def execute(plan,reads,outputs,checkpoint):
    root=Path(plan["original_root"])
    need(plan["schema"]=="hepta.staged-three-accepted.saved-NPZ-inputs.v1"
         and plan["trials"]==[list(v) for v in TRIALS]
         and plan["new_exp_log_enabled"] is False,"fixed_new_zero_exp_diagnostic")
    pins=plan["files"];seen={}
    def raw(name):
        value,pin=reads.read(root/name,pins[name],4<<20)
        seen[name]=pin
        return value
    original=unique_json(raw("MANIFEST.json"))
    need(all(original[name]==pin for name,pin in pins.items() if name!="MANIFEST.json"),
         "new_subset_bound_to_original_whole_manifest")
    order=unique_json(raw("science/INPUT_ORDER.json"))
    ids=order["ids"]
    need(type(ids) is list and len(ids)==len(set(ids))==512 and all(type(v) is int for v in ids)
         and order["indices"]==list(range(512)),"original_complete_training_order")
    search=unique_json(raw("science/SEARCH_RESULT.json"))
    need(search["complete"] is True and search["failed"] is None and search["active"] is None
         and set(search["seeds"])=={"7103","8207","9301"},"retained_complete_search_record")
    for seed,k in TRIALS:
        selected=search["seeds"][str(seed)]
        need(selected["selected_k"]==k and selected["status"]=="accepted"
             and selected["accepted_for_retained_training_domain"] is True
             and selected["selection_provisional"] is False,"fixed_original_three_choices")
    arithmetic=Arithmetic(checkpoint);work=Work()
    outputs.state.update(input_reads=seen)
    outputs.state_getters=dict(arithmetic=arithmetic.report,registered_work=work.report)
    conclusions=[]
    outputs.open_rows("NPZ_MEMBERS.jsonl")
    for seed,k in TRIALS:
        prefix="science/"+str(seed)+"/k"+str(k)+"/"
        summary=unique_json(raw(prefix+"SUMMARY.json"))
        decision=unique_json(raw(prefix+"DECISION.json"))
        proposal=unique_json(raw(prefix+"PROPOSAL.json"))
        need(decision["accepted"] is True and set(decision["checks"])==CHECKS
             and all(v is True for v in decision["checks"].values())
             and summary["CE_evaluation_status"]=="evaluated" and summary["CE_rows_completed"]==512,
             "retained_acceptance_is_historical_only")
        need(proposal["seed"]==seed and proposal["k"]==k and proposal["qualified"] is True
             and proposal["slot"]["k"]==k,"same_frozen_slot_wrapper")
        bias_raw=raw(prefix+"CANDIDATE_BIAS.npz")
        bias_name="image_refiner_2_bias.npy"
        bias,bias_members=reads.selected(bias_raw,{bias_name},{bias_name:("<f8",(64,))},checkpoint)
        words=[value[0].hex() for value in struct.iter_unpack("<d",bias[bias_name])]
        need(words==proposal["slot"]["proposed_bias_hex"]
             and bias_members[bias_name]["payload"]["sha256"]==proposal["slot"]["candidate_bias_sha256"],
             "retained_candidate_bias_words_and_pin")
        fold=Fold(seed,k,ids,arithmetic)
        trace_name=str(seed)+"_k"+str(k)+"_NEW_CHEAP_ROWS.jsonl"
        outputs.open_rows(trace_name)
        for start in range(0,512,32):
            checkpoint()
            name=prefix+"ARRAYS_"+str(start).zfill(3)+".npz"
            values,members,counts=volume(raw(name),reads,ids,start,checkpoint)
            for local in range(32):
                index=start+local
                means,proof,payloads=row(index,ids[index],local,values,counts,arithmetic,work)
                evidence=fold.add(index,ids[index],means,proof)
                evidence["saved_array_payloads"]=payloads
                outputs.append_row(trace_name,evidence)
                work.bump("rows_completed",1)
            outputs.finish_volume(trace_name)
            outputs.append_row("NPZ_MEMBERS.jsonl",dict(seed=seed,k=k,start=start,completed_rows=32,
                relative=name,archive_identity=pins[name],selected_members=members))
            outputs.finish_volume("NPZ_MEMBERS.jsonl")
            work.bump("volumes_completed",1)
            outputs.state.update(current_trial=dict(seed=seed,k=k,completed_rows=fold.rows),input_reads=seen)
            outputs.checkpoint_progress()
        outputs.close_rows(trace_name)
        conclusion=fold.finish(summary)
        conclusion.update(source_SUMMARY=pins[prefix+"SUMMARY.json"],source_DECISION=pins[prefix+"DECISION.json"],
            source_PROPOSAL=pins[prefix+"PROPOSAL.json"],source_candidate_bias=pins[prefix+"CANDIDATE_BIAS.npz"],
            candidate_bias_member=bias_members[bias_name],
            historical_five_gate_acceptance=True,new_five_gate_acceptance=None)
        outputs.save(str(seed)+"_k"+str(k)+"_NEW_CHEAP_SUMMARY.json",conclusion)
        conclusions.append(conclusion)
    need(set(seen)==set(pins),"complete_fixed_new_diagnostic_inputs")
    for name,pin in pins.items():
        _,last=reads.read(root/name,pin,4<<20)
        need(last==seen[name],"new_diagnostic_first_last_inputs_equal")
    reads.require_closed()
    need(work.actual["rows_completed"]==1536 and work.actual["volumes_completed"]==48
         and work.actual["saved_CE_payloads_checked"]==3072
         and work.actual["saved_law_integer_products"]==1443840
         and work.actual["full_law_MAC_integer_products"]==983040,"all_new_registered_saved_value_work")
    return dict(complete=True,phase="zero_exp_exact_saved_values",trials=conclusions,
        all_requested_saved_value_comparisons_equal=all(t["all_requested_saved_value_comparisons_equal"] for t in conclusions),
        arithmetic=arithmetic.report(),registered_work=work.report(),input_pins=seen,
        original_trace_restored=False,original_history_gate_released=False,new_model_calls=0,
        new_reverse_API_calls=0,new_LP_solves=0,new_exp_log_calls=0,
        scope="New exact arithmetic on original NPZ words; historical full execution and missing TRACE evidence are not recovered.")
