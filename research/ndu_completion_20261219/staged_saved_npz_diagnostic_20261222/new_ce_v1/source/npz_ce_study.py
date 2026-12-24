"""Thin fixed-input successor: new original CE graph and exact context support."""
import hashlib
import struct
from pathlib import Path
from exact_cost import need
from npz_cheap_math import Arithmetic,FLOAT_METRICS
from npz_cheap_rows import Work,volume
from npz_cheap_study import unique_json,TRIALS,CHECKS
from npz_ce_budget import IntervalWork
from npz_ce_core import packets,CEFold
from npz_ce_robust import analyze


def fragments(values):
    def function(raw,name):
        text=raw.decode("utf-8")
        start=text.index("def "+name+"(")
        stops=[i for marker in ("\n\ndef ","\n\nclass ") if (i:=text.find(marker,start+1))>=0]
        return text[start:min(stops) if stops else len(text)].strip()
    current=values["source/saved_ce_functions.py"]
    for name,origin in (("bump","row_metrics"),("interval_score","row_metrics"),
                        ("actual_moment","root_acceptance")):
        need(function(current,name)==function(values["references/"+origin+".py"],name),
             "unchanged_original_pure_function:"+name)


def rows(raw,seed,k,ids):
    lines=raw.splitlines(keepends=True)
    need(len(lines)==512 and all(line.endswith(b"\n") and len(line)<=65536 for line in lines),
         "all_512_complete_prior_cheap_lines")
    records=[unique_json(line) for line in lines]
    for i,row in enumerate(records):
        need(row["schema"]=="hepta.new-saved-NPZ.cheap-row.v1" and row["seed"]==seed and row["k"]==k
             and row["input_index"]==i and row["identifier"]==ids[i]
             and row["original_trace_restored"] is False,"same_complete_prior_cheap_order")
    return records


def execute(plan,prior,prior_source,values,reads,outputs,checkpoint):
    fragments(values)
    root,cheap_root=Path(plan["original_root"]),Path(prior["root"])
    need(plan["schema"]=="hepta.staged-three-accepted.saved-NPZ-inputs.v1"
         and plan["trials"]==[list(v) for v in TRIALS] and plan["new_exp_log_enabled"] is False,
         "unchanged_original_cheap_input_plan_not_new_CE_permission")
    need(prior["schema"]=="hepta.new-NPZ-CE.prior-cheap-inputs.v1"
         and len(prior["files"])==8 and prior["actual_H"]["exit_code"]==0
         and all(prior["actual_H"][key] is True for key in
             ("output_complete","output_durable","terminal_status_confirmed","stdout_eof","stderr_eof")),
         "fixed_root_observed_prior_cheap_H0")
    pins,seen,prior_seen=plan["files"],{},{}
    def raw(name):
        value,pin=reads.read(root/name,pins[name],4<<20);seen[name]=pin;return value
    def cheap_raw(name):
        value,pin=reads.read(cheap_root/name,prior["files"][name],4<<20);prior_seen[name]=pin;return value
    original=unique_json(raw("MANIFEST.json"))
    need(all(original[name]==pin for name,pin in pins.items() if name!="MANIFEST.json"),
         "same_original_whole_manifest_bindings")
    cm=unique_json(cheap_raw("MANIFEST.json"))
    need(all(cm["files"][name]==pin for name,pin in prior["files"].items() if name!="MANIFEST.json"),
         "same_prior_cheap_complete_manifest")
    cr=unique_json(cheap_raw("RESULT.json"))
    frozen={**prior_source["files"],"SOURCE_MANIFEST.json":prior["source_manifest_pin"]}
    need(cr["complete"] is True and cr["status"]=="verified_equal"
         and cr["diagnosis"]["complete"] is True
         and cr["diagnosis"]["all_requested_saved_value_comparisons_equal"] is True
         and cr["source_before"]==cr["source_after"]==frozen
         and cr["runtime_first_last_files_equal"] is True
         and cr["diagnosis"]["input_pins"]==pins
         and cr["original_trace_restored"] is cr["original_history_gate_released"] is False,
         "complete_new_cheap_result_same_sources_and_original_inputs")
    order=unique_json(raw("science/INPUT_ORDER.json"));ids=order["ids"]
    need(type(ids) is list and len(ids)==len(set(ids))==512 and all(type(v) is int for v in ids)
         and order["indices"]==list(range(512)),"same_complete_training_context_order")
    search=unique_json(raw("science/SEARCH_RESULT.json"))
    need(search["complete"] is True and search["failed"] is None and search["active"] is None
         and set(search["seeds"])=={"7103","8207","9301"},"retained_complete_fixed_search")
    for seed,k in TRIALS:
        chosen=search["seeds"][str(seed)]
        need(chosen["selected_k"]==k and chosen["status"]=="accepted"
             and chosen["accepted_for_retained_training_domain"] is True
             and chosen["selection_provisional"] is False,"same_original_preselected_candidates")
    arithmetic=Arithmetic(checkpoint);work=Work();budget=IntervalWork(checkpoint)
    def work_report():
        value=work.report();del value["new_exp_log_calls"]
        value["scope"]="New NPZ/law/payload checks only; original interval work is separately recorded."
        return value
    outputs.state.update(original_input_reads=seen,prior_cheap_reads=prior_seen)
    outputs.state_getters=dict(robust_Fraction_work=arithmetic.report,
        registered_payload_work=work_report,new_interval_work=budget.report)
    conclusions=[];outputs.open_rows("NPZ_MEMBERS.jsonl")
    for seed,k in TRIALS:
        prefix="science/"+str(seed)+"/k"+str(k)+"/";stem=str(seed)+"_k"+str(k)
        summary=unique_json(raw(prefix+"SUMMARY.json"))
        decision=unique_json(raw(prefix+"DECISION.json"));proposal=unique_json(raw(prefix+"PROPOSAL.json"))
        need(decision["accepted"] is True and set(decision["checks"])==CHECKS
             and all(v is True for v in decision["checks"].values())
             and summary["CE_evaluation_status"]=="evaluated" and summary["CE_rows_completed"]==512,
             "original_acceptance_preserved_not_readopted")
        need(proposal["seed"]==seed and proposal["k"]==k and proposal["qualified"] is True
             and proposal["slot"]["k"]==k,"same_preselected_slot_wrapper")
        bias_name="image_refiner_2_bias.npy"
        bias,members=reads.selected(raw(prefix+"CANDIDATE_BIAS.npz"),{bias_name},
                                    {bias_name:("<f8",(64,))},checkpoint)
        need([v[0].hex() for v in struct.iter_unpack("<d",bias[bias_name])]==proposal["slot"]["proposed_bias_hex"]
             and members[bias_name]["payload"]["sha256"]==proposal["slot"]["candidate_bias_sha256"],
             "same_actual_candidate_bias_words")
        cheap_summary=unique_json(cheap_raw(stem+"_NEW_CHEAP_SUMMARY.json"))
        need(cheap_summary["seed"]==seed and cheap_summary["k"]==k and cheap_summary["rows"]==512
             and cheap_summary["input_ids"]==ids
             and cheap_summary["all_requested_saved_value_comparisons_equal"] is True
             and cheap_summary["source_SUMMARY"]==pins[prefix+"SUMMARY.json"],
             "same_complete_new_cheap_summary")
        cheap_rows=rows(cheap_raw(stem+"_NEW_CHEAP_ROWS.jsonl"),seed,k,ids)
        fold=CEFold(seed,k,ids,budget,checkpoint);trace=stem+"_NEW_CE_ROWS.jsonl";outputs.open_rows(trace)
        for start in range(0,512,32):
            checkpoint();name=prefix+"ARRAYS_"+str(start).zfill(3)+".npz"
            arrays,members,counts=volume(raw(name),reads,ids,start,checkpoint)
            for local in range(32):
                index=start+local;cheap=cheap_rows[index]
                packet=packets(index,ids[index],local,arrays,counts,cheap,work)
                for role in ("baseline","candidate"):
                    for metric in FLOAT_METRICS:
                        payload=arrays[role+"_"+metric+".npy"][local*2560:(local+1)*2560]
                        need(cheap["saved_array_payloads"][role]["score_words"][metric]==
                             dict(bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()),
                             "same_prior_cheap_score_words")
                record=fold.add(index,ids[index],packet)
                record.update(prior_cheap_delta=cheap["delta"],prior_cheap_negative_flags=cheap["negative_flags"],
                    prior_cheap_rows=prior["files"][stem+"_NEW_CHEAP_ROWS.jsonl"])
                outputs.append_row(trace,record);work.bump("rows_completed",1)
            outputs.finish_volume(trace)
            outputs.append_row("NPZ_MEMBERS.jsonl",dict(seed=seed,k=k,start=start,completed_rows=32,
                relative=name,archive_identity=pins[name],selected_members=members))
            outputs.finish_volume("NPZ_MEMBERS.jsonl");work.bump("volumes_completed",1)
            outputs.state.update(current_trial=dict(seed=seed,k=k,completed_rows=fold.rows),
                original_input_reads=seen,prior_cheap_reads=prior_seen)
            outputs.checkpoint_progress()
        outputs.close_rows(trace)
        conclusion=fold.finish(summary,decision)
        moment_pin=outputs.save(stem+"_NEW_MOMENTS.json",dict(schema="hepta.new-NPZ.complete-moments.v1",
            seed=seed,k=k,N=512,input_ids=ids,eta=5,denominator_power=160,rows=fold.saved_moments,
            new_CE_rows=outputs.files[trace],prior_cheap_rows=prior["files"][stem+"_NEW_CHEAP_ROWS.jsonl"],
            original_trace_restored=False))
        robust=analyze(seed,k,ids,fold.saved_moments,cheap_rows,arithmetic,checkpoint)
        robust.update(moment_source=moment_pin,prior_cheap_rows=prior["files"][stem+"_NEW_CHEAP_ROWS.jsonl"])
        robust_pin=outputs.save(stem+"_NEW_ROBUST.json",robust)
        conclusion.update(source_SUMMARY=pins[prefix+"SUMMARY.json"],source_DECISION=pins[prefix+"DECISION.json"],
            source_PROPOSAL=pins[prefix+"PROPOSAL.json"],source_candidate_bias=pins[prefix+"CANDIDATE_BIAS.npz"],
            prior_cheap_summary=prior["files"][stem+"_NEW_CHEAP_SUMMARY.json"],moment_source=moment_pin,
            robust_source=robust_pin,robust_all_four_certified=robust["all_four_robust_conditions_certified"],
            robust_root_gate=robust["root_strict_gate"],robust_maximum_ratio_upper=robust["maximum_ratio_upper"],
            robust_gain_lower=robust["root_gain_lower_bound_without_new_log"],
            historical_five_gate_acceptance=True,new_five_gate_acceptance=None)
        outputs.save(stem+"_NEW_CE_SUMMARY.json",conclusion);conclusions.append(conclusion)
    need(set(seen)==set(pins) and set(prior_seen)==set(prior["files"]),"all_fixed_new_CE_inputs_read")
    for base,declared,first in ((root,pins,seen),(cheap_root,prior["files"],prior_seen)):
        for name,pin in declared.items():
            _,last=reads.read(base/name,pin,4<<20)
            need(last==first[name],"new_CE_first_last_full_input_identity")
    reads.require_closed();budget.require_complete()
    need(work.actual==dict(saved_CE_payloads_checked=3072,saved_law_integer_products=1443840,
        full_law_MAC_integer_products=0,cost_proof_attempts=1536,cost_proof_completed=1536,
        rows_completed=1536,volumes_completed=48),"exact_new_payload_registered_work")
    return dict(complete=True,phase="new_original_interval_CE_then_exact_fixed_context_support",trials=conclusions,
        all_requested_saved_value_comparisons_equal=all(t["all_requested_saved_value_comparisons_equal"] for t in conclusions),
        new_interval_work=budget.report(details=True),robust_Fraction_work=arithmetic.report(),
        registered_payload_work=work_report(),input_pins=seen,prior_cheap_pins=prior_seen,
        original_trace_restored=False,original_history_gate_released=False,new_model_calls=0,new_reverse_API_calls=0,
        new_LP_solves=0,new_exp_calls=budget.proof["new_reward_exp_keys"],new_CE_log_calls=6150,
        scope="All exp/log and support arithmetic are newly computed. Saved-value equality never restores missing original execution traces.")
