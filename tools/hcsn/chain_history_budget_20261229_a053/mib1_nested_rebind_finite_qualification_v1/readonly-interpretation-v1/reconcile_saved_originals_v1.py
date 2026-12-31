"""Read-only reconciliation of sealed originals; never imports numerical modules."""
from pathlib import Path
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(__file__).resolve().parent

def pin(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def load(name):
    return json.loads((ROOT/name).read_bytes())

def words(raw_hex):
    raw=bytes.fromhex(raw_hex)
    if len(raw)!=32 or raw[:4]!=b"MIB1":
        raise ValueError("stored codec")
    return [int.from_bytes(raw[i:i+4],"little") for i in range(4,32,4)]

def main():
    checks=[]
    def check(name,condition):
        checks.append({"name":name,"pass":condition is True})
        if condition is not True:
            raise AssertionError(name)
    plan=load("RUN_PLAN_V1.json")
    inputs=load("QUALIFICATION_INPUTS_V1.json")
    parent=load("first_run_v1/RESULT.json")
    child=load("first_run_v1/child/RESULT.json")
    parent_final=load("first_run_v1/FINAL_EVENT.json")
    child_final=load("first_run_v1/child/FINAL_EVENT.json")
    seal=load("first_run_v1/child/CANDIDATE_SEAL.json")
    summary=load("first_run_v1/child/REFERENCE_SUMMARY.json")
    terminal=load("execution-transport-v1/TERMINAL_TOOL.original.json")
    candidates=[json.loads(line) for line in
        (ROOT/"first_run_v1/child/CANDIDATE_RECORDS.original.jsonl").read_bytes().splitlines()]
    references=[json.loads(line) for line in
        (ROOT/"first_run_v1/child/REFERENCE_RECORDS.original.jsonl").read_bytes().splitlines()]
    check("actual_terminal_exit0",terminal["exit_code"]==0)
    reported=json.loads(terminal["output"])
    check("terminal_success_and_actual_child0",reported["success"] is True
          and reported["child_exit_code"]==0)
    check("terminal_parent_result_pin",reported["result_pin"]==pin(ROOT/"first_run_v1/RESULT.json"))
    check("parent_final_binding",parent_final["result_pin"]==reported["result_pin"]
          and parent_final["success"] is True)
    check("child_final_binding",child_final["result_pin"]==pin(ROOT/"first_run_v1/child/RESULT.json")
          and child_final["success"] is True)
    check("one_supervisor_child_no_retry",parent["launches"]==1
          and parent["child_exit_code"]==0 and parent["retry"]==0)
    for result in (parent,child):
        check("original_success_flag",result["success_before_final_store"] is True
              and result["failure"] is None and result["recovery_errors"]==[])
    clean=parent["owned_cleanup"]
    for key in ("normal_stage_may_succeed","cleanup_complete","direct_child_reaped",
                "group_empty","within_original_work_deadline"):
        check("owned_"+key,clean[key] is True)
    check("no_signals_errors_or_remaining",
          clean["signals"]==clean["errors"]==clean["remaining_child_witness"]
          ==parent["remaining_child_witness"]==[])
    check("no_unexpected_residual",clean["unexpected_residual_after_leader_exit"] is False)
    check("parent_post_store_deadline",parent_final["after_result_seconds"]<60)
    check("child_post_store_deadline",child_final["after_result_seconds"]<45)
    for name,expected in plan["inputs"].items():
        check("unchanged_current_input_"+name,pin(ROOT/name)==expected)
    for actual in (parent["input_pins_before"],parent["input_pins_after"],
                   child["input_pins_before"],child["input_pins_after"]):
        check("complete_original_input_guard",actual==plan["inputs"])
    for name,expected in parent["child_original_outputs"].items():
        check("parent_saved_original_"+name,pin(ROOT/"first_run_v1"/name)==expected)
    for name,expected in child["original_output_pins"].items():
        check("child_saved_original_"+name,pin(ROOT/"first_run_v1/child"/name)==expected)
    check("input_seal_before_import",
          load("first_run_v1/child/INPUT_SEAL.json")["candidate_imports"]==0
          and load("first_run_v1/child/INPUT_SEAL.json")["reference_imports"]==0)
    check("candidate_seal_before_reference",seal["reference_imports"]==seal["reference_calls"]==0)
    check("candidate_full_seal",seal["records_pin"]==pin(ROOT/"first_run_v1/child/CANDIDATE_RECORDS.original.jsonl"))
    check("68_rows_both_orders",len(candidates)==len(references)==68
          and [r["id"] for r in candidates]==[r["id"] for r in references]==plan["case_ids"])
    check("actual_counts",child["counts"]==plan["expected_runtime_counts"])
    check("sealed_profile_before_reference",
          seal["profile"]==child["candidate_profile"]==plan["expected"]["candidate_profile"])
    totals={key:0 for key in child["candidate_profile"]}
    ref_by={r["id"]:r for r in references}
    input_by={r["id"]:r for r in inputs["cases"]}
    decisions={-1:0,0:0,1:0}
    risk_signs={"negative":0,"zero":0}
    ends=[]
    for row,ref in zip(candidates,references):
        ident=row["id"]
        check(ident+"_reference_pass",ref["passed"] is True)
        for i,assertion in enumerate(ref["checks"]):
            check(ident+"_stored_predicate_%03d"%i,assertion["pass"] is True)
        check(ident+"_profile_keys",set(row["calls"])==set(totals))
        for key,value in row["calls"].items():
            totals[key]+=value
        if row["kind"]=="value":
            case=input_by[ident]
            check(ident+"_expected_outcome",row["ok"] is case["expect"]["ok"]
                  and row["phase"]==case["expect"]["phase"])
            check(ident+"_exact_call_vector",row["calls"]==inputs["call_vectors"][case["call_vector"]])
            if not row["ok"]:
                check(ident+"_exact_rejection",row["error"]["code"]==case["expect"]["code"]
                      and row["error"]["type"]=="RebindRejected" and row["result"] is None)
            else:
                result=row["result"];a=result["expected_current"];b=result["replacement"]
                old,new=words(a["state_hex"]),words(b["state_hex"])
                check(ident+"_only_nested_parameter_change",old[4:]==new[4:]
                      and new[:4]==case["new_box"]["items"]
                      and old[0]<=new[0]<=new[1]<=old[1] and old[2]<=new[2]<=new[3]<=old[3])
                check(ident+"_generation",int(b["generation"])==int(a["generation"])+1)
                check(ident+"_complete_history",len(a["history"]["observations_ascii"])==old[4]
                      and b["same_history_object_as_expected"] is True and b["different_history"] is None)
                for flag in ("external_premises_authenticated","parameter_coverage_verified",
                             "consumer_commit_performed","numerical_qualification_inherited",
                             "observation_or_label_consumed"):
                    check(ident+"_false_"+flag,result[flag] is False)
        else:
            old,new=words(row["old_state_hex"]),words(row["new_state_hex"])
            q=ref["true_posterior"];num,den=int(q["numerator"]),int(q["denominator"])
            check(ident+"_saved_q_in_both",den>0 and new[5]*den<=num*1073741824<=new[6]*den
                  and old[5]*den<=num*1073741824<=old[6]*den)
            check(ident+"_nested_saved_intervals",old[5]<=new[5]<=new[6]<=old[6])
            expected_direction=1 if new[5]>536870912 else (-1 if new[6]<=536870912 else 0)
            check(ident+"_saved_decision",row["decision"]==expected_direction)
            decisions[row["decision"]]+=1
            for action,saved in zip(row["actions"],ref["risk_differences"]):
                check(ident+"_saved_action_"+str(action["baseline"]),
                      action["action"]==(expected_direction or action["baseline"])
                      and action["baseline"]==saved["baseline"] and action["action"]==saved["action"])
                difference=saved["conditional_risk_difference"]
                dn,dd=int(difference["numerator"]),int(difference["denominator"])
                raw_chosen=(den-num) if action["action"]==1 else num
                raw_base=(den-num) if action["baseline"]==1 else num
                check(ident+"_saved_risk_"+str(action["baseline"]),
                      dd>0 and dn<=0 and dn*den==(raw_chosen-raw_base)*dd)
                risk_signs["negative" if dn<0 else "zero"]+=1
            if row["step_index"]==4:
                ends.append({"id":ident,"true_posterior":q,"decision":row["decision"],
                    "new_interval_q30":new[-2:],"old_interval_q30":old[-2:],
                    "new_width_units":new[6]-new[5],"old_width_units":old[6]-old[5]})
    check("aggregate_observed_profile",totals==child["candidate_profile"])
    check("all_2276_saved_reference_assertions",
          sum(len(r["checks"]) for r in references)==2276==summary["metrics"]["assertions"]
          and summary["metrics"]["failed_assertions"]==0)
    check("no_reference_candidate_calls",summary["metrics"]["candidate_calls_by_reference"]==0)
    check("21_weight_updates_32_risks",summary["metrics"]["weight_updates"]==21
          and summary["metrics"]["risk_differences"]==32)
    check("P08_no_filter_replay",ref_by["P08"]["history_bytes"]==65536
          and ref_by["P08"]["unchanged_interval_q30"]==[536870912]*2
          and summary["metrics"]["long_history_filter_updates"]==0)
    check("S00_remains_noncoverage",ref_by["S00"]["all_model_inclusion_established"] is False
          and ref_by["S00"]["semantic_witness_posterior"]=={"numerator":"3","denominator":"4"}
          and ref_by["S00"]["unchanged_interval_q30"]==[0,0])
    check("original_child_resource_limits",
          child["resources"]=={"as":[536870912]*2,"cpu":[30,35],
             "fsize":[1048576]*2,"affinity":[parent["chosen_cpu"]]})
    names=["first_run_v1/"+n for n in plan["controller_outputs"]]
    names+=["first_run_v1/child/"+n for n in plan["child_outputs"]]
    total_bytes=sum((ROOT/n).stat().st_size for n in names)
    check("12_output_files_post_store",len(names)==12 and total_bytes==310607
          ==reported["post_store_output_bytes"] and total_bytes<4194304)
    result={"schema":"a053.mib1-rebind.saved-original-reconciliation.v1",
        "checks":checks,"passed":all(c["pass"] for c in checks),"check_count":len(checks),
        "candidate_imports_by_reconciliation":0,"candidate_calls_by_reconciliation":0,
        "reference_imports_by_reconciliation":0,"filter_updates_by_reconciliation":0,
        "actual_supervisor_exit":0,"actual_child_exit":0,
        "source_of_numbers":"only sealed original values; no recurrence or candidate helper invoked",
        "parent_after_result_seconds":parent_final["after_result_seconds"],
        "decision_counts_over_16_continuations":{str(k):v for k,v in decisions.items()},
        "conditional_risk_difference_signs_over_32":risk_signs,
        "final_track_states":ends,"actual_profile":totals,"total_output_bytes":total_bytes,
        "external_premises_authenticated":False,"parameter_coverage_verified":False,
        "ordinary_consumer_calls":0,"scope":"finite authored functional arithmetic, not empirical gain"}
    with (OUT/"READONLY_RECONCILIATION_V1.json").open("x",encoding="utf-8") as stream:
        json.dump(result,stream,sort_keys=True,indent=2);stream.write("\n")
    print(json.dumps({"passed":result["passed"],"checks":len(checks),"candidate_calls":0,
        "decision_counts":result["decision_counts_over_16_continuations"],
        "risk_signs":risk_signs,"final_track_states":ends},sort_keys=True))

if __name__=="__main__":
    main()

